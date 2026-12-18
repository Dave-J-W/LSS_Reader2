# MCA "Fit setup" sub-tab (#738, piece B of #736)

Design approved by the owner in the scoping sitting of 2026-12-17 (main man, by menus and mockups). It was revised
once after two adversarial reviews: one checked it against the code, one looked for holes in the design. This is
piece B of #736, the owner's review of the MCA fitting GUI. Pieces C (components and live display, #740/#743),
D (saving, #744/#413) and E (comparisons, #742) come back to the owner with their own mockups later. They are not in
this spec.

## Why

The owner, 2026-12-17: "It's not clear if presets really work or change all the parameters as they should. … I should
be able to understand the fitting model from the GUI: tail yes or no, what kind; step yes or no, what kind, etc etc etc.
… The entire fit configuration GUI needs a reconstruction."

Two surveys of the code at 00214370 found about 45 settings that change a fit. About 25 are on the panel, about 10 in
Preferences and on the MCA tab, and about 10 more plus some 20 module constants are in code only. They also found:
- No control picks the element or the line. Three separate guesses (`guess_family` for the noise mask, `edge_crossed` /
  `_families` for the scatter gate, the nearest Kα/Lα for the Fit check's partner) can disagree.
- The family lines at the window's edge (#365) are built but never passed from the window (experiment.py:481).
- Family lines inside the window are not fitted with table ratios.
- The high-side shrink (#567) is not in the code.

## Decisions (the owner, 2026-12-17)

| Topic | Decision |
|---|---|
| Place | A sub-tab of the MCA tab, **Fit setup**: "the panel has become large enough to be a tab" |
| Layout | Controls on the left, spectra previews on the right (mockup "A with C's preview") |
| Presets | A preset sets every control on the tab: "a preset just changes what visible controls are set to, this ensuring all options are open to user" |
| File-dependent rows | Target, centres, range, element ticks and calibration each store a mode: **from file / suggested**, or **pinned: value** (owner, after review) |
| Edited preset | The name becomes **Custom**, with a short line saying what changed: "from Tail, scatter held · changed: step off". The model line stays |
| Tiers | Each part shows its main controls, and an **Advanced** fold holds the rest |
| Preferences | Every preference that changes an MCA fit moves into the tab: data weights, the recommender, per-element fits, elements summed, PyMca beside |
| Monitor rule | "every technique should have its own monitor rule" (owner, after review). MCA's own rule goes in the Data strip, and a preset sets it. Splitting the rule for the other techniques is its own issue |
| Data choices | Normalisation, calibration, element ticks and the MCA monitor rule live in a **Data strip above all MCA sub-tabs** (owner, after review). It is visible on Spectra, Fit setup and the rest, and a preset sets it |
| Code-only switches | Exposed under Advanced: tail and step bounds, starts and freeing one at a time; the fallback, credible-test and limits switches; noise from the elastic and error scaling; the escape gate and shifts; a rate-law file |
| Not built | Shown in place, **greyed, with the reason** |
| File inputs | Beam energy, edge, dead-time factors, live time and count rates are shown, with an override (and Load rates…) |
| Other codes | "should be under 'preset', as it is a higher-level selection" |
| Target and window | "Add better controls for the window size, which element is being fitted (neodymium, copper, etc), whether the family of fluo lines is being fitted" |
| Previews | 1, 2 or 4 spectra at once. By default they span the scan; they jog together or one by one. Every change refits the shown spectra, with a ghost of the old fit (toggle off), and each preview redraws as its refit arrives |
| Background plot | "a 'background' plot … that makes it apparent how the background options can model the excitation scatter over a larger energy range", toggled by a button beside 1 / 2 / 4 |
| Fit check | Gets the same 1 / 2 / 4 switch |
| Old presets | "Don't worry about 2.1.8 backwards-compatibility for recipes/presets, there's not much to lose there" |

Main result: each preset says whether the scan's main result is the sum or Combined. Both are always saved and
plottable, and the export names which one it wrote.

gidder's four provisional answers for #739 are a `TO-CONSIDER` on #739: the fallback refits with the preset's model,
centre and width held; no extra width-error term; the recommender stays within rung 0; built-ins default to Combined
where a file has several elements. The last changes output numbers, so it needs an `OUTPUT_DECISIONS` row and a
rule-16 real-data test.

## Layout

```
MCA tab
┌ Data strip (every sub-tab) ────────────────────────────────────────────────────────┐
│ elements ☑1…☑7 [All] [Centre] (from file ▾) · normalise [Monc ▾] · calibration (from file ▾) │
│ · monitor rule (MCA) [level 1 ▾] · absorbers: <global value> (Preferences)            │
└────────────────────────────────────────────────────────────────────────────────────┘
  Spectra | Fit setup | Fit check | Elements | Element checks | Compare presets
┌ Fit setup ─────────────────────────────────────────────────────────────────────────┐
│ Preset [Custom ▾] from Tail, scatter held · changed: step off  [Save as][Rename][Delete] │
│ Fitting code [Reader ▾]  beside: XeRay (always) · ☐ PyMca [series ▾]  ▸ Advanced      │
│ Model: <one paragraph, built from what the last fit or refit actually used>            │
├──────────────────────────────┬─────────────────────────────────────────────────────┤
│ parts, each with ▸ Advanced  │ [1][2][4] [Background]  sum ▾   jog all ◀◀ ◀ ▶ ▶▶      │
│ (scrolls; "show all Advanced")│ ☑ ghost  ☑ components  ☐ stacked  ☑ log               │
│                              │ 1, 2 or 4 previews; the Background plot below them    │
│ [Fit lines]                  │                                                       │
└──────────────────────────────┴─────────────────────────────────────────────────────┘
```

- **Sub-tab order.** Fit setup is inserted after Spectra. The Fit check's page lookup (`mcaCheckShown`,
  mainwindow.py:15325, `currentIndex()-1`) assumes today's order and must be made index-free in B1.
- **The Data strip** is the one home of the element ticks, the normalisation, the calibration and the MCA monitor
  rule. It drives the Spectra plot, Sum All and both fits.
  - Normalisation's coupling to the SPEC plot through the Monc-photons mode (`syncMonitorSources`,
    mainwindow.py:2075-2080, 3385-3395) is kept and named in the Addendum.
  - The absorber model stays global (a physical setup shared with reflectivity). The strip shows its value with a link
    to Preferences, and presets don't set it.
- **The model line** is built from what the last fit or refit actually used (its resolved options and notes), not from
  the controls. Where the controls ask for something the engine can't do yet, both are shown: "Target Nd L3 (asked) ·
  fitted with family guessed: Nd L". The same paragraph is saved in the result's recipe.
- **Portrait screen** (`LSS_TEST_SCREEN=portrait`): the previews move below the controls, and the Background plot below
  them.

## Precedence (what wins)

1. **Target** fixes the element and family for every fit path, replacing the three guesses. The data checks still run:
   if the scan never crosses the chosen edge, or the main line falls outside the window, the model line and the part
   say so. The fit is not refused.
2. **Centres** come from Target. An edited centre may move within the centre tolerance (0.5 × the width); beyond it
   the part warns and the model line says so.
3. **Window** and the energy range are **one control**:
   - its modes are line ± keV, line ± N FWHM (around Target's line, or the edited centre) and fixed range;
   - the MCA tab's Range field (`mca_range`) stays the Spectra and Sum All range;
   - the fit uses the Window. "Fixed range" may be set to "same as the Range field".
4. **From file or pinned.** Built-in presets keep every file-dependent row on "from file / suggested". A user preset
   may pin a value. A pinned value that doesn't fit the file (an element the table lacks, a line outside the spectrum,
   a calibration from another detector) is flagged in place and in the model line. Pinning a calibration asks first.
5. **Workbook restore** (`restoreWorkbookSettings`, `RESTORED_SECTIONS`) applies first; a preset chosen afterwards
   overrides it.

## Parts and controls

The code names come from the surveys, which give file:line for each. "Cost" says what a row needs:
- **row:** the setting exists in the fit code; it needs a row in the presets' `OPTIONS` table (#763), its
  `to_options` mapping and a recipe key, plus the control. It is a fitcore change: a `card:` line in CI, and every
  golden's `# preset:` line changes once;
- **engine:** new fit code (a module constant becomes a parameter, or a new feature);
- **greyed:** not built, shown greyed with the reason.

**One engine** (the owner, 2026-12-17, on #739, the one fit model: "every option should combine with every other, one
engine"). The sum fit and the per-element fit become one engine: rung 0's options (shape, several peaks, fitted
escape, fixed or detector width, fallback) go into the per-element engine, and rung 0 stays a preset of it. So the
panel never greys a control because of the engine. A control is greyed only when an input is missing (the rate blur
without count rates) or the feature is not built.

Until that engine lands, today's code still fits the sum and the elements apart. A control that today's code applies
to only one of them says so ("sum fit only", "elements only"), and the Background part keeps two rows of terms. These
labels say what the code does now. They are not a design choice: each goes when the one engine takes that option in.

| Part | Main controls | Advanced | Cost |
|---|---|---|---|
| **Preset** | preset drop-down, Save as / Rename / Delete; fitting code (Reader; PyMca and Larch greyed until #751); beside: XeRay always, PyMca on/off with series or each spectrum; legacy Fit dialog (`mca_fit_legacy`) | PyMca SNIP width (0.15 keV), lines (main) | row (PyMca, legacy); fitting code greyed (#751) |
| **Target** | element from the line table's 27 families: K for Ca–Y (with its gaps), L for La, Nd, Sm, Eu, Gd, Tb, Dy, Er, Lu, Pb. The line choice depends on the element: K, or L as one family (L3 / L2 / L1 apart are greyed "not in the line table"); other elements greyed "not in the line table". Edge from the table, with an override; from file / suggested (from the scan's edge crossing) or pinned | — | engine (one choice feeds the noise mask, the scatter gate, the Fit check partner and `family=`) |
| **Family lines** | fit: none / at the window's edge (#365) / all in the window; ratios: table held / free / one scale per group; tick each line (lines ≥ 1 % of the strongest) | edge spill (1 detector width) and strength (0.3); beside the scatter: family / none (today's "Other lines") | at the edge: row (the sum fit only, `family` added to `FIT_LINES_KEYS`; until Target lands its family comes from `guess_family`, and the model line says so); all in the window, with table ratios: engine; spill and strength: engine |
| **Window** | box: line ± keV / line ± N FWHM / fixed range; low and high side apart, with the resulting range shown; from file / pinned | scatter shape (E0 −2.4 / +0.6 keV), scatter sizing (−0.5 / +0.6, gap 0.45), below-edge margins (0.03 keV for the scatter, 0.020 for the escape scale), escape fit (−0.30 / +0.15) and scale (−0.25 / +0.15) windows, elastic window for noise (−0.6 / +0.4), held-background side bands (> 1.5 FWHM) | box: row (x_range, half width); every Advanced window: engine; "shrink the high side until the area plateaus": greyed (#567) |
| **Inputs** | beam (from file, override); edge (from Target); dead-time factors (from the file's #@DCT, display: always applied); live time (#@CTIME); count rates (none in file → Load rates…) | — | beam and edge override: engine; per-element live time: engine (taken as 1 today); rates input: engine (unblocks the rate blur) |
| **Peaks and centres** | centres (from Target, editable within tolerance), fix; peaks, at most, sensitivity (σ) | — | row (centres per precedence 2) |
| **Line** | shape Gaussian / Lorentzian / pseudo-Voigt (sum fit only until #739); tail on, held or free (elements only until #739); step likewise; two-width core greyed (studied) | tail share bounds (0–0.8) and start; tail length (5–500 eV) and start; step (0–1 per keV) and start; free share, length and step one at a time; pulls on centre and FWHM (15 / 15 eV); pull share (0.5); FWHM bounds (30–500 eV) | shape, tail, step: row (exist); bounds and starts: engine (`_SHAPE_BOUNDS`, `_SHAPE_STARTS`); free one at a time and pull share: row |
| **Width** | source auto / detector / series sum; detector noise (120 eV) with "set" (else measured from the elastic, `noise_set`); fixed FWHM (0 = fitted) | noise from the elastic (`width_from_run`); Si Fano (0.115); width range (0.5–2.5×); centre tolerance (0.5×) | source, noise, FWHM: row (sum fit only until #739); `width_from_run`: row (passed from the window); Fano and ranges: engine |
| **Escape** | Si escape none / strip / auto / fitted (the per-element fit strips only until #739); scale one per energy scan / Reed and Ware | detection gate (0.7); shifts (−20 / +60 eV) | mode: row; gate and shifts: engine |
| **Scatter** | held: elastic, Compton (elements only until #739; held only on scans that cross an edge, by the gate); rate blur with its law (greyed without rates); other elements' lines (greyed, #635) | rate-law file; Kβ/Kα in the scatter (0.15); reuse shapes from the last fit | held parts and law: row (exist); law file and reuse: row; Kβ/Kα: engine |
| **Background** | terms constant / slope / curvature / cubic (two rows, sum fit and elements, until #739); source own / the sum's × scale / held | — | row (exist) |
| **Corrections** | dead time (display: the #@DCT factors are always applied); pile-up τ ± σ, Auto, the scan's own τ; sum peaks as components greyed | — | pile-up: row |
| **Statistics** | weights Poisson (Cash) / data weights, with the error model in force named (`errorModel.budget`); choose the method from the scan's conditions (the recommender) | fallback; credible test; limits when refused; limit CL (0.95); line Δχ² (25); misfit χ² (10); width error cap (0.25); scale errors by √(χ²/dof) | weights, recommender: row (sum fit only until #739; the per-element fit is always Poisson); fallback, limits: row (`fit_line_series` takes them, the window doesn't pass them); credible, CL, Δχ², misfit, cap: engine; scale errors: row |
| **Checks and output** | main result sum / Combined; per-element fits (`mca_elements`); Fit check partner ± (300 eV); merge window (0.1 × the grid step) | Compare: QAIC margin (2.0), line p (0.05) | main result: engine (#739); per-element fits: row (it no longer hides the element sub-tabs: they stay and say "per-element fits are off"); partner, merge: row, not fit settings, marked "check/output" |

The **Data strip** (above the sub-tabs) holds the element ticks, All and Centre (from file / pinned), normalisation
(Monc, Monc Photons, Monb, Mond, None), calibration (from file / pinned; per-element calibration in its Advanced) and
the MCA monitor rule. It also holds **align the elements before summing** (the owner, 2026-12-17, on #766, each
element's energy calibration: "add it as a control. It would be an obvious improvement when the summed elements are
fit"). Each element of each point is moved by its energy offset and rate law (card s53), then the elements are added.
The control is on/off plus the offsets' source: provisionally the scan's own low-rate points, else a table per
beamtime. Its row comes with gidder's code (cost: engine). Gain matching and a bad-channel mask are greyed (not built). Their cost is a row each in the
recipe and preset.

Defaults are today's, except where #739 or a decision above changes them. "Show all Advanced" opens every fold. A
control that acts on nothing for this file stays visible and says why.

## Previews

- **Default points**, per type of experiment (the rule-16 list):
  - energy scan crossing an edge: the weakest (pre-edge), just above the edge, the hottest, the last;
  - energy scan with no edge crossing: the first, a third, two thirds, the last;
  - XFNTR curve: low Qz, near Qc, the peak, high Qz;
  - time series or burn: the first, the hottest, the middle, the last;
  - detection-limit set: the weakest and the strongest;
  - single spectrum: 1 panel.
  With fewer spectra than panels, the panel count drops. With 2 panels: the weakest and the hottest; with 1: the
  hottest. With several scans selected, each title names its scan. Clicking a title picks another point.
- **Jogging.** ◀ ▶ on each panel steps it one point. "Jog all" moves every panel together, by one point or by a tenth
  of the scan. A sum / element selector applies to all panels.
- **What a refit is.** A preview refits its point with the series' held shapes, as Fit lines would at that point.
  - Changing a point-level setting (line parts, window, background terms, escape mode) refits only the shown points.
  - Changing a sum-level setting (width source, noise, held scatter, background source, the elements summed) first
    refits the series' sum, which takes seconds to tens of seconds with the scatter held. The panels say "refitting
    the series' sum…".
  - The sum result is cached by a hash of the settings it depends on.
  - Invariant (tested): a preview at point k equals Fit lines at point k under the same settings.
- **Execution.**
  - Refits run in the worker processes (`lss_core.procpool`), one fit per distinct point (the Background plot shares
    the hottest point's fit).
  - A typed field refits on editing finished; a spin box or tick after 300 ms of quiet.
  - Each settings change raises a generation number. Items not yet started for an older generation are dropped, and a
    finished result of an older generation is discarded. Only the latest settings' result is drawn.
  - Results don't depend on the number of workers (I48).
  - The per-refit budget is measured on the public NX data and a synthetic seven-element scan in B2, and written into
    the Addendum. It isn't promised here.
- **Before any fit**, the previews fit their points with the preset's settings, and the sum is fitted first where the
  settings need it. With no scan selected, they say "select a scan".
- **While Fit lines runs**, the previews pause and show the last state. Fit lines' results then replace their ghosts.
  The Fit setup sub-tab and the Data strip are greyed, showing "fitting… (Stop to change)", until the run ends or is
  stopped; the rest of the window stays usable (the owner's answer on #743, 2026-12-17: "Locked until it ends").
- **Ghost.** While a panel waits it shows "refitting…" and the ghost of its previous fit (dashed; toggled off by
  "ghost"). It redraws with χ²/dof and the area beside the previous area.
- **Components** on each panel as lines (core, tail, step, background, held scatter, escape, family lines), with
  toggles for components, stacked areas and log. This matches C's decisions, and C reuses the same drawing code.
- **Background plot**, toggled by the **Background** button. It shows the hottest point's fit (following the sum /
  element selector) over a wide range, from min(line − 1 keV, E0 − 2.4 keV) to E0 + 0.8 keV. It draws:
  - the data, with y clipped to the data's range;
  - each background piece as its own line, each only over its defined range (the held scatter from E0 −2.4 to +0.6
    keV): polynomial terms, held elastic, held Compton, family lines, escape;
  - their sum. Pieces are solid inside the fit window, and dashed and labelled "not fitted here" outside it;
  - the fit window shaded, and the scatter's shape and sizing windows marked;
  - lines that are not modelled (other elements' lines, #635; the elastic's Si escape) labelled where they show.

  On scans where the scatter is not held (fixed beam, XFNTR, or no edge crossed), it says so and draws only the
  polynomial. Its purpose (the owner): "makes it apparent how the background options can model the excitation scatter
  over a larger energy range". The previews draw the background too, inside their window.

## Behaviour

- **Presets and Custom.** Choosing a preset sets every stored row.
  - "changed:" compares only stored preset rows against the preset. File-dependent rows compare by mode ("from file"
    against "pinned"), not by value, so a new file never makes a preset Custom.
  - Preview controls (1 / 2 / 4, Background, ghost, log, jog) are not preset rows.
  - Editing a row back to the preset's value returns to the preset's name.
  - At most three changes are listed, then "and N more".
  - Saving stores every row's resolved value, so a later default change never alters a saved preset.
- **One source of truth.** The tab writes through to the same preference keys that other readers use (`mca_elements`,
  `mca_fit_data_weights`, `mca_fit_recommended`, `mca_line_options`, `mca_preset`, `mca_fit`). The main window, the
  Experiment layout (expgui/fluo.py:358-372), scripts and live remakes then see the same values.
  - B1 lists every reader of the moved settings and the widget names that tests, ngui (ngui/layout.py) and the
    Preferences dialog's NOT_IN_DIALOG test use, and moves them.
  - A test checks that the Experiment layout gets the tab's values.
- **Remakes.** Every non-default row reaches the recipe's keywords, not only the preset's label (live.py:286-290).
  Tested: a remake reproduces every non-default control. 2.1.8 presets and recipes need not be read (owner).
- **The window's text.** Labels stay short. Each control has a one-sentence tooltip pointing to its Addendum entry
  (AGENTS.md rule 9). The Addendum gets one entry per part, listing that part's controls, rather than one entry per
  control.
- **Not available.** A greyed control gives its reason in place. It lights up when the file or a later build supports
  it.
- **Fit check 1 / 2 / 4.** The Fit check gets the same switch and panel layout, showing the series fit (not refits) at
  those points. C adds live filling and the rest.

## Code layout

The tab lives in `views/fitsetup*.py` and doesn't import mainwindow, as `views/mcapresetpanel.py` doesn't today. The
Data strip is in `views/mcadatastrip.py`. B1 announces its mainwindow.py changes on #738 before making them (AGENTS.md).

## Work split

| Step | Who | What |
|---|---|---|
| A1, #763 (open) | gidder | presets schema 2, rung 0 as `fit-lines`, the `OPTIONS` table (29 rows) |
| A1b | gidder | rows for every "row"-cost control; `Option.part` takes the tab's parts and the Data strip; recipe keys and `to_options` for each; `card: none — exposes settings at today's values` |
| B1 | gui man | the Data strip; the Fit setup sub-tab with every part and Advanced fold, built from `OPTIONS`; preset, Custom and changed line, model line from the resolved options; precedence; from file / pinned; moves from Preferences and the MCA tab with write-through; the index-free Fit check lookup. Engine and greyed rows are shown greyed with their reason |
| B2 | gui man | previews: default points, jogging, refits through the pool with generations and debounce, the sum cache, the ghost, components; the measured budget; the Fit check's 1 / 2 / 4 switch |
| B3 | gidder, then gui man | the Background plot: gidder evaluates each background piece of a fit over a wide range, for the sum fit and the per-element fit, escape and family lines as components (more than `Comparison.curves`, which is per-element and in-window only); gui man draws it |
| A2… | gidder | the engine rows, each its own PR with a card: Target (replacing the three guesses), family lines in the window with table ratios, the Advanced windows and thresholds as parameters, the beam and edge overrides, per-element live time, the rates input, then #739's one model (shape, width, escape, scatter and terms for every fit; main result) |
| M | main man | #764: a monitor rule per technique (reflectivity, GID, burn, EXAFS, MCA), the owner's ruling |

B1 can merge after A1b. Each engine row lights up its greyed control when it lands.

## Testing

- GUI tests with the `recorder` fixture, asserting `recorder.exceptions == []`:
  - every row round-trips through a preset (save, reload, equal);
  - choosing a built-in sets every row;
  - editing makes Custom with the right changed line, and editing back returns to the preset;
  - a new file doesn't make a preset Custom;
  - the model line matches the resolved options;
  - greyed controls give their reasons;
  - the moved settings reach the fit and the Experiment layout;
  - the Fit check still finds its pages with Fit setup inserted;
  - the portrait layout fits.
- Preview tests:
  - the default points per type of experiment;
  - jogging;
  - a change during a refit draws only the latest generation;
  - a typed field refits once;
  - the ghost toggles;
  - the preview equals Fit lines at the same point and settings;
  - results don't depend on the pool (I48).
- Every added row changes every golden window text's `# preset:` line once (deliberate). Run
  `test_fitlines_window` and `test_gid_script_window` before each such PR.
- Rule 16: a default that changes output numbers (Combined as the main result) ships with its `OUTPUT_DECISIONS` row
  and its real-data test (`private: N passed on <sha>`).
- Rule 17: a card for each engine row worked out on data (`card: sNN`).

## Out of scope here

- C: components and live filling elsewhere (#740, #743).
- D: saving, HDF5 and the Plot tab (#744, #413).
- E: comparisons (#742).
- Constraints between fits (#750).
- The choice of fitting code itself (#751).
- The monitor rule for the other techniques (#764).
- The Experiment layout's fluorescence panel. It reads the same preference keys, as today, until it is scoped.
