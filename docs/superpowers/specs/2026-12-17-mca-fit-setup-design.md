# MCA "Fit setup" sub-tab (#738, piece B of #736)

Design approved by the owner in the scoping sitting of 2026-12-17 (main man, by menus and mockups). This is piece B of
#736, the owner's review of the MCA fitting GUI. Pieces C (components and live display, #740/#743), D (saving, #744/#413)
and E (comparisons, #742) come back to the owner with their own mockups later. They are not in this spec.

## Why

The owner, 2026-12-17: "It's not clear if presets really work or change all the parameters as they should. … I should
be able to understand the fitting model from the GUI: tail yes or no, what kind; step yes or no, what kind, etc etc etc.
… The entire fit configuration GUI needs a reconstruction."

Two surveys of the code at 00214370 (`views/mcapresetpanel.py`, `lss_core/fitcore/`, `lss_core/fitlines.py`,
`lss_core/mcaelements_fit.py`, Preferences) found about 45 settings that change a fit. Of those, 25 are on the panel,
about 10 are in Preferences and on the MCA tab, and about 10 plus some 20 constants are in code only. The surveys also
found:
- no control picks the element or the line;
- the family lines at the window's edge (#365) are built but never switched on from the window;
- family lines inside the window are not modelled;
- the high-side shrink (#567) is not in the code.

## Decisions (the owner, 2026-12-17)

| Topic | Decision |
|---|---|
| Place | A sub-tab of the MCA tab, **Fit setup**, beside Spectra, Fit check, Elements and Compare: "the panel has become large enough to be a tab" |
| Layout | Controls on the left, spectra previews on the right (mockup "A with C's preview") |
| Presets | A preset sets **every** control on the tab, the energy range and centres included: "a preset just changes what visible controls are set to, this ensuring all options are open to user" |
| Edited preset | The name becomes **Custom**, with a short line saying what changed: "from Tail, scatter held · changed: step off". The model line stays |
| Tiers | Each part shows its main controls, and an **Advanced** fold holds the rest |
| Preferences | Every preference that changes a fit **moves into the tab**: data weights, the recommender, per-element fits on or off, the elements summed, PyMca beside, the monitor rule |
| MCA tab data choices | Normalisation, energy calibration and the element ticks **move into the tab** too, so a preset sets them |
| Code-only switches | Exposed under Advanced: tail and step bounds, starts and freeing one at a time; the fallback, credible-test and limits switches; noise from the elastic and error scaling; the escape gate and shifts; a rate-law file |
| Not built | Shown in place, **greyed, with the reason** ("no count rates in this file", "not built: #635") |
| File inputs | Beam energy, edge, dead time, live time and count rates are **shown, with an override** (and Load rates…) |
| Other codes | "should be under 'preset', as it is a higher-level selection": the fitting code and the codes run beside it sit with the preset |
| Target and window | "Add better controls for the window size, which element is being fitted (neodymium, copper, etc), whether the family of fluo lines is being fitted" |
| Previews | 1, 2 or 4 spectra at once. By default they span the scan, and they jog together or one by one. Every change refits all shown spectra, with a ghost of the old fit (toggle off), and each preview redraws as its refit arrives |
| Background plot | "add a 'background' plot to the fit setup plots that makes it apparent how the background options can model the excitation scatter over a larger energy range", toggled by a button beside 1 / 2 / 4 |
| Fit check | Gets the same 1 / 2 / 4 switch (C will build on it) |
| Old presets | "Don't worry about 2.1.8 backwards-compatibility for recipes/presets, there's not much to lose there" |

Main result (per preset, from the sitting): each preset says whether the scan's main result is the sum or Combined.
Both are always saved and plottable, and the export names which one it wrote.

gidder's four provisional answers for #739 are a `TO-CONSIDER` on #739, and the owner may override them. They are:
- the fallback refits with the preset's own model, centre and width held;
- no extra width-error term;
- the recommender stays within rung 0;
- built-in presets default to Combined where a file has several elements.

## Layout

```
MCA tab:  Spectra | Fit setup | Fit check | Elements | Compare
┌ Fit setup ───────────────────────────────────────────────────────────────────────┐
│ Preset [Custom ▾] from Tail, scatter held · changed: step off  [Save as][Rename][Delete] │
│ Fitting code [Reader ▾]   beside: XeRay (always) · ☐ PyMca [series ▾]  ▸ Advanced    │
│ Model: <one paragraph stating every choice>                                           │
├──────────────────────────────┬────────────────────────────────────────────────────┤
│ parts, each with ▸ Advanced  │ [1][2][4] [Background]  sum ▾   jog all ◀◀ ◀ ▶ ▶▶     │
│ (scrolls; "show all Advanced")│ ☑ ghost of previous fit  ☑ components  ☐ stacked  ☑ log │
│                              │ ┌ preview ┐┌ preview ┐   each: title (role · point,  │
│                              │ └─────────┘└─────────┘   energy), ◀ ▶, refit state,    │
│                              │ ┌ preview ┐┌ preview ┐   χ²/dof, area (was …)         │
│                              │ └─────────┘└─────────┘                                │
│ [Fit lines]                  │ ┌ Background (wide range) ───────────────────────┐  │
│                              │ └────────────────────────────────────────────────┘  │
└──────────────────────────────┴────────────────────────────────────────────────────┘
```

The **model line** states every choice in one paragraph, built from the controls, for instance:
"Nd L3 (Lα1) · elements 1–7 summed, per Monc, each fitted · Gaussian + tail (held), family lines in the window (table
ratios), straight background, elastic + Compton held, escape fitted · window line −0.30/+0.45 keV · dead time,
pile-up 0.85 ± 0.12 µs · Poisson · main: Combined". A part the file can't support is marked in it, e.g. "rate blur
waits: no count rates". The same paragraph is saved in the result's recipe.

## Parts and controls

The code names come from the surveys, which give file:line for each. "Badge" says what a row costs:
- **GUI:** the setting exists, and only a control is new;
- **engine:** new fit code is needed (gidder; #739 or the issue named);
- **greyed:** not built, shown greyed with the reason.

| Part | Main controls | Advanced | Badge |
|---|---|---|---|
| **Preset** | preset drop-down, Save as / Rename / Delete; fitting code (Reader; PyMca and Larch greyed until #751); beside: XeRay always, PyMca on/off with series or each spectrum | PyMca SNIP width (0.15 keV), lines (main) | GUI; fitting code greyed (#751) |
| **Target** | element (the edge table's families, Ca–Lu); line K / L3 / L2 / L1 with its main line's energy; edge from the table, with an override; suggested from the scan's edge crossing | L2 and L1 edges | engine: one choice replaces the three guesses (noise family `guess_family`, the scatter gate `edge_crossed`/`_families`, the Fit check partner); L2/L1 engine |
| **Family lines** | fit: none / at the window's edge (#365) / all in the window; ratios: table held / free / one scale per group; tick each line (lines ≥ 1 % of the strongest) | edge spill (1 detector width) and strength (0.3); beside the scatter: family / none (today's "Other lines") | at the edge: GUI (pass `family=`); all in the window: engine |
| **Window** | box: line ± keV / line ± N FWHM / fixed range; low side and high side apart, with the resulting range shown | scatter shape (E0 −2.4 / +0.6 keV), scatter sizing (−0.5 / +0.6, gap 0.45), below-edge margin (0.03 keV), escape fit (−0.30 / +0.15) and scale (−0.25 / +0.15) windows, elastic window for noise (−0.6 / +0.4), held-background side bands (> 1.5 FWHM) | GUI for the box (x_range, half width); constants GUI; "shrink the high side until the area plateaus" greyed (#567) |
| **Data** | element ticks 1–7, All; fit each element (`mca_elements`); normalise (Monc, Monp, Monc photons, None); monitor rule (level); absorbers; calibration (from file, editable) | per-element calibration (on); gain matching between elements (greyed: flag only today); bad-channel mask (greyed) | GUI (moved from the MCA tab and Preferences: `mcaElementBoxes`, `mca_channels`, `mca_elements`, `mcaNormComboBox`, `monitor_doubt`, `mcaCalib*`) |
| **Inputs** | beam (from file, override); dead time (from file); live time (#@CTIME); count rates (none in file → Load rates…) | — | GUI for beam and edge override; per-element live time engine (taken as 1 today); rates input engine (unblocks the rate blur) |
| **Peaks and centres** | centres (from Target, editable), fix; peaks, at most, sensitivity (σ) | — | GUI |
| **Line** | shape Gaussian / Lorentzian / pseudo-Voigt; tail on, held or free; step on, held or free; two-width core greyed (studied) | tail share bounds (0–0.8) and start; tail length bounds (5–500 eV) and start; step bounds (0–1 per keV) and start; free share, length and step one at a time; pulls on centre and FWHM (15 / 15 eV); pull share (0.5); FWHM bounds (30–500 eV) | GUI; Lorentzian and pseudo-Voigt for elements engine (#739) |
| **Width** | source auto / detector / series sum; detector noise (120 eV); fixed FWHM (0 = fitted) | noise from the elastic (on); Si Fano (0.115); width range (0.5–2.5×); centre tolerance (0.5×) | GUI; width and noise for elements engine (#739) |
| **Escape** | Si escape none / strip / auto / fitted; scale one per energy scan / Reed and Ware | detection gate (0.7); shifts (−20 / +60 eV) | GUI; fitted per element engine (#739) |
| **Scatter** | held: elastic, Compton; rate blur with its law (greyed without rates); other elements' lines (greyed, #635) | rate-law file; Kβ/Kα in the scatter (0.15); reuse shapes from the last fit | GUI; scatter for the sum and a one-element detector engine (#739) |
| **Background** | terms constant / slope / curvature / cubic; source own / the sum's × scale / held | — | GUI; one set of terms for every fit (#739) |
| **Corrections** | dead time; pile-up τ ± σ, Auto, the scan's own τ beside it; sum peaks as components greyed | — | GUI |
| **Statistics** | weights Poisson (Cash) / data weights; choose the method from the scan's conditions (the recommender) | fallback; credible test; limits when refused; limit CL (0.95); line Δχ² (25); misfit χ² (10); width error cap (0.25); scale errors by √(χ²/dof) | GUI (moved from Preferences: `mca_fit_data_weights`, `mca_fit_recommended`) |
| **Checks and output** | Fit check partner ± (300 eV); merge window (0.1 × the grid step); main result sum / Combined | Compare: QAIC margin (2.0), line p (0.05) | GUI; main result engine (#739) |

Defaults are today's, except where #739 or a decision above changes them. "Show all Advanced" opens every fold. A
control that acts on nothing for this file (for instance "fit each element" on a one-element detector) stays visible
and says why.

## Previews

- **1 / 2 / 4 panels.** With 4, the default points span the scan:
  - an energy scan: the weakest point (pre-edge), the one just above the edge, the hottest, the last;
  - an XFNTR curve: low Qz, near Qc, the peak, high Qz;
  - with 2 panels: the weakest and the hottest; with 1: the hottest.
  Each panel's title gives its role, point and energy (or Qz); clicking it picks another point.
- **Jogging.** ◀ ▶ on each panel steps it one point. "Jog all" (◀◀ ◀ ▶ ▶▶) moves every panel together, by one point or
  by a tenth of the scan. A sum / element selector applies to all panels.
- **Refit on change.** Every control change refits each shown spectrum in the background, about 1 s each, run side by
  side. Held shapes come from the last series fit, or the series' sum if none. While a panel waits it shows
  "refitting…" and the **ghost** of its previous fit (dashed, toggled off by "ghost of previous fit"). It redraws when
  its own refit arrives, with χ²/dof and the area beside the previous area. Changes made during refits supersede
  them: only the latest settings' result is drawn.
- **Components.** Components are drawn on each panel as lines (core, tail, step, background, held scatter, escape,
  family lines), with toggles for components, stacked areas and log. This matches C's decisions, and C reuses the same
  drawing code.
- **Background plot**, toggled by a **Background** button beside 1 / 2 / 4. It shows one point (by default the hottest,
  following the sum / element selector) over a wide range, from below the window to above the elastic peak, about
  line − 1 keV to E0 + 0.8 keV. It draws:
  - the data;
  - each background piece as its own line: polynomial terms, held elastic, held Compton, family lines, escape;
  - their sum;
  - the fit window shaded, and the scatter's shape and sizing windows marked.

  Its purpose (the owner): "makes it apparent how the background options can model the excitation scatter over a
  larger energy range". It is refitted with the others. The previews draw the background too, inside their window;
  the Background plot shows where it comes from.

## Behaviour

- **Presets.** Choosing a preset sets every control. Editing any control makes the preset **Custom** and writes the
  "from X · changed: …" line, listing at most three changes, then "and N more". Saving a Custom preset asks for a name.
  Built-in names are reserved. The preset file is schema 2 (#763): rows can be added without another schema bump. A
  preset saved before a row existed reads that row at its default.
- **Moving controls.** The moved preferences disappear from the Preferences dialog, and the moved MCA tab controls
  from the MCA tab's top row. Sum All reads the element ticks, normalisation and calibration from the Fit setup tab.
  2.1.8 preferences for them are read once as the starting values, then ignored.
- **The window's text.** Labels stay short. Each control has a one-sentence tooltip pointing to its Addendum entry
  (AGENTS.md rule 9), with the why, the provenance of numbers and the caveats.
- **Not available.** A greyed control gives its reason in place. It lights up when the file or a later build supports
  it, and the model line marks it.
- **Fit check 1 / 2 / 4.** The Fit check gets the same switch and panel layout, showing the series fit (not refits) at
  those points. C adds live filling and the rest.

## Work split

| Step | Who | What |
|---|---|---|
| A1, #763 (open) | gidder | presets schema 2, rung 0 as `fit-lines`, the `OPTIONS` table |
| B1 | gui man | the Fit setup sub-tab with every part and Advanced fold, built from `OPTIONS`. Preset, Custom and changed line, model line. Moves from Preferences and the MCA tab. GUI-badge rows wired; engine and greyed rows shown greyed with their reason ("waits for #739", the issue) |
| B2 | gui man | previews: 1 / 2 / 4, default points, jogging, refit in the background with the ghost, components; the Fit check's 1 / 2 / 4 switch |
| B3 | gui man + gidder | the Background plot: gidder supplies each background piece over a wide range (an extension of `fitcore.compare.Comparison.curves`); gui man draws it |
| A2… | gidder | the engine rows, each as its own PR with a card. Target (replacing the three guesses), family lines at the edge then in the window, window controls, the per-element options from #739 (shape, width, escape, scatter for every fit), main result, per-element live time, the rates input |

Each engine row lights up its greyed control when it lands. B1 can merge before any engine row.

## Testing

- GUI tests with the `recorder` fixture, asserting `recorder.exceptions == []`:
  - every control round-trips through a preset (save, reload, equal);
  - choosing a built-in sets every control;
  - editing makes Custom with the right changed line;
  - the model line matches the controls;
  - greyed controls give their reasons;
  - moved preferences reach the fit.
- Preview tests: the default points for an energy scan and an XFNTR curve; jogging; a change during a refit draws only
  the latest result; the ghost toggles.
- Golden window texts change only where a recipe's preset line changes (deliberate; schema 2).
- Rule 16: a fit default that changes output numbers ships with its real-data test (`private: N passed on <sha>`).
- Rule 17: a card for each engine row worked out on data (`card: sNN`).

## Out of scope here

- C: components and live filling elsewhere (#740, #743).
- D: saving, HDF5 and the Plot tab (#744, #413).
- E: comparisons (#742).
- Constraints between fits (#750).
- The choice of fitting code itself (#751).
- The Experiment layout's fluorescence panel. It takes its preset from the main window, as today, until scoped.
