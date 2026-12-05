# Reflectivity atlas: design (#449)

Owner's request (2026-12-03): one plot that "illustrates everything that goes into the reflectivity curve":
each scan told apart, the absorbers, slits and spot (checkboxes), a click on a point shows its raw data in the
Pilatus tab's ROI close-up, error bars with many displays (violins, 2σ, colour-coded parts linked to the error
budget), the joins, each opening a dialog on a click, the edge fit for Qoff; reused with less clutter for
comparing reduced data, so two sets of defaults (detail, comparison). The design below follows the owner's menu
answers of 2026-12-03 and 2026-12-04, recorded at the end.

It lands first in expgui (View → Experiment layouts (prototype), Reflectivity › Reduce & fit), not in the main
window; the main window follows once the owner has used it.

## 1. Where it goes

- **Reduce & fit page** (`expgui/refl.py`, `ReducePage`): the atlas replaces the two curve cards, "R against
  Qz" (`figR`) and "R/RF against Qz" (`figRF`), with one figure and an **R / R/R_F** switch. The Detail preset
  with every layer off draws what `figR` draws today. The join-factor card (`figJ`), the join table and the
  join close-up card (`figC`) stay as they are.
- **The ROI close-up** sits to the right of the atlas: `roipanel.RoiPanel`, the code of the Pilatus tab's top
  right panel, not a copy.
- **Compare page** (`ComparePage`): the same plotter with the Comparison preset (section 7), in a later step.

## 2. The main axes

- R (or R/R_F) against Qz, log y.
- Each point coloured by **the scan it came from**, from the patch's record (`ReflectivityResult.points` /
  `order`, the chain's origins). Today's `figR` colours by each scan's Qz range, which misnames points in an
  overlap. Scan colours: `SCAN_COLOURS` as now; legend "S# n" up to 8 scans.
- The patched curve as a thin grey line under the points, as now.
- **Background** (checkbox, off in Detail): the background level per point, (B1 + B2)/2 on the same scale as
  R, as its own curve on the main axes.

## 3. Tracks under the curve

Small axes under the main axes, sharing its Qz axis; each has a checkbox in the layer list; the plot's height
is shared among those shown.

| Track | What it draws | Source |
|---|---|---|
| Absorber | foils in, as steps | the scans' absorber per frame |
| Slits | S1 and S2 gaps as steps; a change marked with a tick | SPEC positioners per point |
| Spot | sample X and tilt | SPEC positioners per point |
| Background | B̄/S per point (the background's share of the signal) | the per-scan table (`per_scan`) |
| Monitor | Monc per point | the scan's monitor column |
| ROI offset | the spot's distance from the box centre | the peak finder used by the reduction |
| Dose | the dose each scan has received, as steps | `Experiment.dose` |

A track whose value does not change over the curve is drawn flat and labelled "constant: value", not hidden.
A track with no data (an old file without the positioner) says so in its axes.

## 4. Joins

- **Joins** checkbox (on in Detail): a band over each overlap's Qz range.
- The band's colour is its worst flag, from `Experiment.join_checks` (which leaves out dropped points since
  2026-12-04): slope change, slits moved, sample moved, more than 3σ from the foils, step error. No flag:
  light grey.
- **Possible damage** (owner, 2026-12-04: "a suspicion from bad joint fit and slope differences is enough to
  flag for user inspection"): a join is flagged "inspect: possible damage" when
  - its joint fit is poor: the guard ladder had to shrink the window, or the best rung's χ² p < 0.01
    (`patching.ADEQUATE_P`); **or**
  - the slope change across the join is over 3σ (the join check's slope flag).
  It is a suspicion for the user to inspect, never a correction; the tooltip says which test fired.
- Hover a band: the join's one-line summary (`JoinCheck.summary()`). Click a band: the join dialog (section 6).

## 5. Error displays

One menu, **Errors**; the Detail preset opens on **1σ total bars** (owner, 2026-12-04).

| Choice | What it draws |
|---|---|
| 1σ bars | ±σ, total or measurement only (a second menu item) |
| 2σ bars | ±2σ |
| Shaded band | ±1σ or ±2σ as a band along the curve |
| Violins | a Gaussian of σ_total drawn in the plotted axis: on log R, the spread of log R; width ∝ density. Every k-th point only when the points crowd (k chosen from the pixel spacing) |
| Stacked parts (a): variance shares | the bar is σ_total long, cut into one segment per part, each segment σ_total × the part's share of the variance; the segments add to the total. The legend says "segment ∝ share of the variance" |
| Stacked parts (b): each part's σ | thin bars side by side at the point, each the part's own σ; they do not add linearly, and the legend says so |

The parts, their order and colours are those of Help › Error contributions (`error_budget.reflectivity`,
`errorwindow`): counting (signal) #257de0, counting (background) #f47230, excess #00b894, monitor #f2a600,
patch #ee7fac, between scans #008a17. Both stacked modes are built (owner, 2026-12-04: "Prepare both modes").

## 6. Clicks

**A point:** its frame in the ROI close-up beside the atlas (`RoiPanel.show`), with, as numbers: S, B1, B2,
net, σ, and the point's error parts. A point made of several frames (a sum) shows the first, and says "1 of n".

**A join band: the join dialog**

- **Overlap table:** both scans' points in and near the overlap, each with an in/out tick box, Qz, R, σ and
  its residual to the joint fit.
- **Points either side:** the number the guard ladder chose (2, 1 or 0), shown, not edited (owner,
  2026-12-04).
- **Fit or foil ratio:** both factors with their errors; a choice Fit / Foil ratio / Joint + foil prior.
- **Close-up:** the two scans at the overlap, before and after scaling, the joint fit's curve, and residuals
  below.
- **Apply:** reduces again in the background (the page's worker), and the atlas redraws. The choice is kept in
  the reduction's recipe as drops and factors, as the main window's Ref Patch keeps them. **Cancel** changes
  nothing.

## 7. Two presets

| Layer | Detail (atlas) | Comparison |
|---|---|---|
| Colour | per scan | per dataset |
| Errors | 1σ total bars | 1σ shaded band |
| Tracks | all on | off |
| Joins | on, with flags | off |
| Edge inset | on | off |
| Fits on ROI counts | on | off |
| Background curve | off | off |
| Ratio panel | off | on: each dataset over the first, on a common Qz grid, with the propagated 1σ band |

A preset only sets the layers' ticks and the style; any layer can be ticked on in either. A preset is a
`Style` value (a dataclass), so a script gets the same figure.

## 8. Fits on ROI counts and the edge

- **Edge inset** (checkbox), placed at the edge: the points near Qc, the edge fit's curve
  (`fresnel.Proposal.curve`, kept since 2026-12-04), Qc and Qoff with their errors, and σ_Q from
  `fresnel.fit_edge_resolution`.
- **Fits on ROI counts** (checkbox): every fit the reduction made on the ROI counts, drawn where it acts: the
  Qoff proposals (edge, and smooth with its objective) in the inset, the edge resolution fit's curve.

## 9. Code units

Each unit is testable alone; data flows one way.

1. **`lss_core/atlas.py`** (no Qt, no matplotlib): `atlas(exp, result) -> Atlas`.
   - per point: qz, r, rrf, σ total and its parts, scan, frames, absorber, slits, spot, monitor, background,
     ROI offset;
   - per join: the overlap's point indices in each scan, factor ± error, the guard's points either side, its
     source (fit / known / fit + foil prior / legacy), the join check's flags, the damage suspicion and why;
   - the edge: the Qoff proposal and its curve, σ_Q;
   - notes: what could not be gathered and why.
   Built from what `Experiment.reflectivity` already returns (`ReflectivityResult.joins`, `points`, `order`,
   `per_scan`, `frame_parts`, `settings['drops']`) and `Experiment.join_checks`; no new reduction.
2. **`atlasplot.py`** (matplotlib only): `draw(fig, atlas, style) -> Picks`; `Picks` maps an artist hit to a
   point (scan, frame) or a join. Presets `DETAIL` and `COMPARE`. A comparison is `draw(fig, [atlas, ...],
   COMPARE)`.
3. **`expgui/atlas.py`** (Qt): the widget (canvas, the layer list with checkboxes, the Errors menu, the preset
   menu, the R / R/R_F switch), the RoiPanel beside it, the join dialog.
4. **`expgui/refl.py`**: `ReducePage` hosts the widget in place of `figR`/`figRF`; `ReflModel` passes drops,
   factors and the foil prior to `Experiment.reflectivity` (it passes none today), so that the dialog's Apply
   and the main window's Ref Patch give the same curve.

Core changes the owner allowed (2026-12-04: "Yes make the core changes yourself"), in main since 2026-12-04:
the result keeps its join fits (`ReflectivityResult.joins`); the edge proposal keeps its parameters and curve;
`join_checks` leaves out dropped points.

## 10. Testing

- `lss_core/atlas.py`: on NX school scans 6–9 (public) and on synthetic series (`tests/synthetic`): every
  point has one scan, the parts' variances add to σ_total², each join's overlap indices are inside both scans,
  a synthetic join with a step in slope is flagged as possible damage and a clean one is not, a drop removes
  its point.
- `atlasplot.py`: headless figures, one per preset and per error display; the picks map a known artist to its
  point and join; an old file without positioners draws "no data" tracks without an exception.
- `expgui/atlas.py`: GUI tests (offscreen) that a click on a point shows its frame in the RoiPanel, a click on
  a band opens the dialog, Apply with a point unticked reduces again with that drop and Cancel changes nothing.
- The Detail preset with every layer off reproduces today's `figR` points.

## 11. Order of work

1. `lss_core/atlas.py` and `atlasplot.py`: tracks, error displays, joins with flags, R/R_F, the edge inset;
   in `ReducePage` in place of `figR`/`figRF`.
2. A click on a point → the ROI close-up.
3. The join dialog and reducing again; `ReflModel` passes drops, factors and the foil prior.
4. The Comparison preset on the Compare page.
5. The main window, after the owner has used the prototype.

Each step is its own commit (one issue per commit, #449), with its tooltips, MANUAL_NOTES lines and tests.

## The owner's answers

2026-12-03 (menus): where: expgui Reflectivity first; raw data on a click: an ROI close-up panel beside the
atlas; error displays: all four (1σ/2σ bars, colour-stacked parts, violins, shaded band); scans: a colour per
scan with tracks below (absorber, slits, spot) and checkboxes; the join dialog: all four (overlap points
in/out, points either side, fit or foil ratio, a close-up); more layers: the R/R_F switch, the background, and
"Slope and other sample damage warnings on joins. Any fits that are done on reflectivity ROI counts, like the q
offset characterization"; edge fit: an inset at the edge; comparison: a colour per dataset, a 1σ band and a
ratio panel.

2026-12-04: "Points either side can be displayed rather than edited for now. Prepare both modes for error
bars. Sample damage on a join doesn't have to be guessed perfectly, a suspicion from bad joint fit and slope
differences is enough to flag for user inspection." "Yes make the core changes yourself." At the design
review: write the spec; the atlas replaces the curve plot; damage flagged on a poor fit or a slope change;
the Detail preset opens on 1σ total bars.
