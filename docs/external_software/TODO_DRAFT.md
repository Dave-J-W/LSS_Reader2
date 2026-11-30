# Draft to-dos from the software comparison (2026-11-30)

**Opened as GitHub issues on 2026-11-30 (the issues are now the live list; this file is the record of the draft).** Under `AGENTS.md` rule 15 a task is a GitHub issue; each item
below is written so it can be pasted into one (title, why, steps, done when, suggested labels). Based on
`COMPARISON.md` in this folder, which is a first pass from search results, so the first step of several items
is to check a claim that is only tagged [M] or [?] there. Committed to the repository on 2026-11-30.


| Draft item | GitHub issue |
|---|---|
| A1 reductus overlap joining and uncertainties | #277 |
| A2 NX scans through reductus (parked) | #278 |
| A3 BornAgain for GISAXS and GIOXS (F104) | #279 |
| B1 which fitting tools read `.ort`, resolution column | #280 |
| B2 worked downstream fit (parked) | #281 |
| B3 Mantid normalisation compared with ours (parked) | #282 |
| C1 Qc against SasView and NIST SLD calculators (parked) | #283 |
| C2 HDFView and Mantid NeXus for HDF5 input | a comment on #147 |
| C3 McXtrace for the beam footprint (parked) | #284 |
| C4 Reflectorch beside live updates (parked) | #285 |
| D1 JournalViewer; D2 where this lives (answered: here); D3 who keeps it current | not issues, questions for the owner |
| E1 export as a step on the per-SPEC workbook | #286 |
| E2 "Export all..." in the File menu | #287 |

Order: what the evidence supports doing first. "Needs owner" marks a decision or a fact only the owner has.

---

## A. Do first (they settle claims the comparison could not)

### A1. Read reductus's source and paper: its overlap joining and its uncertainty propagation
- **Why:** reductus is the closest relative of the reader. The comparison could not confirm how it joins
  scans taken at several incident angles, nor which uncertainty terms it propagates. Our joint-fit patch is the
  default only because it passed our own gauntlet; an independent method is the best second opinion.
- **Steps:**
  1. Read the paper (Maranville, Ratcliff, Kienzle, *J. Appl. Cryst.* 51, 1500–1506, 2018) and the source of
     its reflectometry modules (the `reductus` and `reflred` packages on GitHub; confirm the module names).
  2. Write down, in one note under `docs/notes/`: the overlap rule (ratio, fit, or manual scale), the error
     terms (counting, monitor, instrument), what is kept as a covariance, if anything.
  3. Update the reductus card in `COMPARISON.md`: change [M]/[?] to [S] with links.
- **Done when:** the note exists and answers the "overlap joining" and "uncertainty" questions in section 5 of
  `COMPARISON.md`.
- **Suggested labels:** `task`. **Needs owner:** no.

### A2. Run the public NX school reflectivity scans through reductus (or its algorithms) and compare with the reader
- **Why:** a comparison on data both can read is the only fair one. NX school scans 6–9 (three joins) are the
  public reflectivity data; the reader's joint fit and legacy ratio results on them are already in the repo.
- **Steps:**
  1. Find out whether reductus can read SPEC/Pilatus data from a synchrotron or needs a converter. If it
     cannot, use its reflectometry algorithms from Python on a hand-made input, or record that it cannot and stop.
  2. If it runs: reduce scans 6–9, join them, and compare R(Q) and σ(R) with the reader's, point by point,
     with the monitor and absorber conventions written next to each.
  3. Record the differences and their size in `docs/notes/`; add a row to `docs/COMPARISONS.md` only if a
     number of the reader would change (then see rule 11).
- **Done when:** either a table of differences, or a note saying why the comparison cannot be made, and what
  would make it possible.
- **Depends on:** A1. **Suggested labels:** `task`; likely `parked` until A1 is done.

### A3. Evaluate BornAgain for the GISAXS and GIOXS upgrade (F104)
- **Why:** the owner's first deliverables for GISAXS are cuts along qy and qz, refraction-corrected q mapping
  (DWBA), and background and beam-stop masking, after "research on the science workflow and possible importable
  libraries" (`docs/gui/questions.md`, 2026-11-23). GIOXS is off-specular scattering. BornAgain does DWBA
  simulation and fitting for both. Before building our own, find out what it would replace.
- **Steps:**
  1. Check the licence terms for using it as a dependency in a packaged build, and its size in the Windows and
     macOS builds (install it in a scratch environment; do not add it to `requirements-build.txt` yet).
  2. Simulate a simple known GISAXS case (a film, one particle type) and read off the Yoneda position and
     the q axes. Compare with `lss_core`'s own q mapping on a synthetic Pilatus frame.
  3. Write down what a "BornAgain route" and a "our own DWBA route" each cost, in one note.
  4. Check whether an issue for F104 exists before opening one (the search of open `task` issues on
     2026-11-30 found none under that name).
- **Done when:** a note with a recommendation: depend on it, borrow its formulas, or write our own.
- **Suggested labels:** `task`, `lane:gui` or `lane:main-man` (owner's call). **Needs owner:** the choice at
  the end; the example GISAXS and GIOXS data the owner said would come through the local data agent
  (`docs/DATA_NEEDS.md`, row 4).

---

## B. Settle before freezing an export or interface

### B1. Which fitting tools read our `.ort` files, and what do they need from the resolution column?
- **Why:** since 2026-11-29 the `.ort` file can carry σ_Q, one constant per curve (issue #232). The consumers
  (refnx, Refl1D, GenX, RAT/RasCAL2) may want a resolution column, a constant, or a function of Q.
  Whether one constant per curve is enough for them is unknown (the comparison tags it [M]).
- **Steps:** read each tool's documentation for its data-loading and resolution inputs; if a tool is cheap to
  install, load the reader's `.ort` for NX school scans 6–9 (its σ_Q is refused there, so the file keeps three
  columns) and a synthetic curve with σ_Q; record what each does.
- **Done when:** a table, tool by tool, in `docs/notes/`: reads `.ort`? uses σ_Q? needs more?
- **Suggested labels:** `task`. Feeds #148's ORSO work. **Needs owner:** no.

### B2. A worked downstream example: the reader's reflectivity fitted in refnx or Refl1D, on public data
- **Why:** the reader does not fit, and its users hand the curves to fitting programs. A short, tested
  recipe (reader's `.ort` or `_ref.txt` → a fit) shows the hand-off works and gives users a starting point.
  It also gives the covariance export (`lss_core.covariance_export`) a real consumer to be checked against.
- **Steps:** a script in `docs/` (not in `lss_core/`), using public NX school scans 6–9, with the fit's
  layer model stated, and one figure of the fit and its residuals.
- **Done when:** the script runs in a fresh environment and its figure is reproducible.
- **Depends on:** B1. **Suggested labels:** `task`, `parked` (nice to have). **Needs owner:** whether the
  owner wants the recipe in the user manual.

### B3. How Mantid's direct-beam normalisation differs from the reader's monitor-and-absorber route
- **Why:** the two reductions treat different quantities as the reference. A short, written comparison
  helps the manual and any future neutron-style reduction.
- **Steps:** read Mantid's `ReflectometryReductionOne` documentation (linked in `COMPARISON.md`) against
  `docs/PROJECT_CONTEXT.md` and the reduction code; one note, no experiment.
- **Done when:** the note states, for one reflectivity point, which counts are divided by which.
- **Suggested labels:** `task`, `parked`. **Needs owner:** no.

---

## C. Small checks

### C1. Compare the reader's Qc from the subphase with the SLD calculators of SasView and NIST
- **Why:** F79 takes Qc from a subphase list or a typed density. A second source for the numbers (water,
  common salts) is a cheap check.
- **Steps:** list the values the reader uses; compute the same with the NIST/SasView SLD calculator for the
  X-ray energies in use; note any difference above the fourth digit.
- **Done when:** a short table in `docs/notes/`. **Suggested labels:** `task`, `parked`. **Needs owner:** no.

### C2. HDFView and Mantid's NeXus handling as references for the HDF5 input (Stage 4, F29)
- **Why:** the planned HDF5/bluesky reader (`#147`) has no example file yet (`docs/DATA_NEEDS.md` row 6).
  When one arrives, HDFView is the quick way to look inside it and Mantid's NeXus loaders are a reference
  for conventions.
- **Steps:** none until the file arrives; then note the layout found and compare with NeXus conventions.
- **Done when:** a layout note exists. **Suggested labels:** attach to `#147`, not a new issue.

### C3. McStas or McXtrace for the beam footprint and slit effects (open questions OQ-1 to OQ-3)
- **Why:** the dose per area needs the beam size at the sample, which is not the slit opening. A simulation
  of the focused beam through S1 might show how much of the profile the slits cut.
- **Steps:** only if the owner wants it; McXtrace is the X-ray sibling and would be the right one for 15-ID-C.
- **Done when:** a decision to do it or drop it. **Suggested labels:** `task`, `parked`. **Needs owner:** yes.

### C4. Reflectorch beside live updates (research)
- **Why:** the reader updates reductions while a scan runs (D57); Reflectorch does fits on the fly at
  neutron instruments. A live reduction could feed a live fit, if the error bars are right.
- **Steps:** none now; revisit when a fitting hand-off exists.
- **Suggested labels:** `parked`. **Needs owner:** whether live fitting is wanted at all.

---

## D. Housekeeping and decisions for the owner

### D1. What is JournalViewer?
It is on the owner's software menu and the comparison could not tell what it does. One line from the owner
fills the card.

### D2. Where this comparison should live (answered 2026-11-30: committed here, `docs/external_software/`)
Today it is in an untracked folder of this working copy and disappears with the cloud container. Options:
commit it as `docs/external_software/` (then it needs the `.gitignore` or exclude line removed), keep it in
a gist or the owner's own notes, or turn it into an issue per tool. The owner's call.

### D3. Keep the comparison current
Whoever checks a claim changes its tag and dates the card. Add a "Run on <date>" line for anything actually
run. Re-read the matrix before quoting it anywhere (for example in the manual).

---

## E. Added by the owner, 2026-11-30

### E1. Do all exporting as a processing step on the main config/save file
- **The owner's request:** "do all exporting as a processing step on the main config/save file."
- **My reading (an assumption; confirm with the owner):** the "main save file" is the per-SPEC workbook
  (`lss_core.workbook`, the Excel file that already stores each result with its settings and `recipe`, and
  saves automatically). Today Export is driven by the window's current state: it writes `_ref.txt`, `_rrf.txt`,
  the sidecars and the `.ort` from what is on screen. The change would make Export a function of a **saved
  result plus export options**, run on the workbook, so that the window, a script and a later session all
  produce the same files from the same record.
- **Why it follows from the research:** reductus is reproducible because its output is a function of a recorded
  pipeline (a git hash and the steps); refnx's "To code" button does the same for its models. Our workbook
  already records the recipe; export would become the next step in that record. It would also make "re-export
  with another error model or another file format" possible without redoing the reduction, and would give the
  fitting tools of B1 and B2 one place to read from.
- **Steps (a plan, not yet checked against the code):**
  1. List every export path today (`_ref.txt`, `_rrf.txt`, covariance sidecar and combined JSON, `.ort`,
     fluorescence `_flu.txt`, GID outputs, burn outputs, the scripts' `save()`), and for each, what it needs
     that the workbook does not yet hold (for example Qc, Qoff, the dropped-point masks, the footprint).
  2. Write the missing inputs into the workbook result (or into its Settings sheet), so a result is sufficient
     to export without the window.
  3. Add one function, for example `export(workbook_result, formats, options)`, and make the window's Export,
     the Script pane and `lss_core`'s scripting call it.
  4. Record the export itself as a step in the workbook (what was written, when, with which options), so a
     re-export is visible, and so "export" shows in the reproducible record.
  5. Keep the legacy files byte-identical: the fixtures in `tests/reference/legacy_export/` are the check
     (`AGENTS.md` rule 3).
- **Answered by the owner, 2026-11-30:**
  - **The save file is the per-SPEC workbook** (not the preferences file, not a new main config).
  - **What Export uses:** "what's on the screen (save it to the workbook first) **or** the latest result."
    So Export first saves the on-screen result to the workbook, then exports from that saved record; where
    there is nothing on screen, it uses the latest saved result. (Reading: the "or" is a fallback, not a
    choice shown to the user. Confirm.)
  - **One click, or a visible step?** Not answered; I assume one click with the step running behind it, as
    Save already works (D56), until the owner says otherwise.
  - **Older saved versions:** not asked again; the answer implies the latest only.
- **Done when:** the window's Export and the scripts produce the same files from a workbook alone, a result
  can be re-exported in a new session with the SPEC file closed, and the legacy fixtures pass unchanged.
- **Related:** F105 (export name), D61 ("Export moves to the File menu" in ngui), D53 and D56 (automatic saving),
  issue #148 (ORSO and per-second export). Open a new issue; do not append to #148.
- **Suggested labels:** `task`, `lane:main-man` (it touches `workbook.py`, the export code and the scripting
  API); the window side is `lane:gui`. **Needs owner:** whether Export stays one click (assumed yes).

### E2. "Export all" (File menu): choose the output formats and select reduced results by hand
- **The owner's request (2026-11-30):** "an 'export all' function that has selectable output formats, and allows
  selecting [...] manually (mouse clicks are ctrl-clicks)."
- **Answered by the owner, 2026-11-30:**
  - **What is selected:** **reduced results** (the saved results of the workbook), **not raw scans**. A click
    selects one result, ctrl-click adds or removes others.
  - **Where the command goes:** **in the File menu**, **not as a button** in the window.
  - **Where the files go, for now:** the **`extracted_data`** folder (the owner, 2026-11-30: "the folder is
    called 'extracted_data'"; first said as "the 'reduced data' folder that we always have").
- **My reading (assumptions to confirm):**
  - The command writes, for every selected result, each format the user ticks (for example `_ref.txt`,
    `_rrf.txt`, the `.ort` file, the covariance sidecar or combined JSON, fluorescence `_flu.txt`, GID outputs),
    with the choice remembered between sessions (Preferences). It runs on the saved workbook results (E1) and
    reduces nothing new, so the earlier question about a scan with no saved result no longer arises.
  - **The folder, as found in the repository (2026-11-30):** `extracted_data` exists in the public NX school
    sample as a sibling of the SPEC file, `sample_data/NX_school/2026sep/extracted_data/`, next to
    `20260923` (the SPEC file), `pilatus/` and `do_files/`. It holds earlier reductions, for example
    `dppc_ref.txt`, `dppc_rrf.txt` and `dppc_*_gid.txt`. So I read it as: a folder named `extracted_data`
    beside the SPEC file, in the experiment's data directory. Nothing in the code uses the name today:
    Export now opens in the folder of the last export (the `export_folder` preference), else in the SPEC
    file's own folder (`MainWindow.exportProposal`). "Export all" would make `extracted_data` the default.
    **Not confirmed:** that every experiment has this folder (or whether the code should create it when
    missing), and whether "for now" means it becomes a preference later (assumed yes).
- **Steps (a plan, not checked against the code):**
  1. Build E1 first: one export function over a workbook result.
  2. A File-menu item, "Export all...", that opens a dialog with two parts: the formats that apply to the
     selected kinds of result (tick boxes), and a list of the workbook's saved results (click and
     ctrl-click), with "select all" and "select the one on screen" shortcuts.
  3. Output to `extracted_data` beside the SPEC file, named by F105's rule `<SPEC file>_<sample>_S<scans>` per result, and
     never a silent overwrite (Export already says which files it replaced, `MainWindow.exportNotice`).
  4. A message per result in the Messages pane (never a blocking dialog, `AGENTS.md`): files written,
     files replaced.
  5. A scripted equivalent in `lss_core` and a line in `docs/SCRIPTING.md`, so a batch runs without the window.
- **Things to settle first (questions for the owner):**
  - ~~If `extracted_data` does not exist beside the SPEC file: create it, or ask for a folder?~~ **Answered
    (owner, 2026-11-30): create it if missing, and say so in Messages.**
  - A saved result that has several versions: export the latest only? (Assumed yes, as for E1.)
  - Several results in one go: all into the one folder with the F105 names, or a sub-folder per result?
    (Assumed all into the one folder.)
- **Done when:** with two or more results selected by click and ctrl-click and two formats ticked, the files
  are in `extracted_data`, the Messages pane lists them, and the same call from a script writes the
  same bytes.
- **Related:** F105 (export name), Q-UI-B9 (Save is the workbook, Export a text file), D61, issue #148. Open a
  new issue; the File-menu item also needs the manual line (`docs/MANUAL_NOTES.md`) when built.
- **Suggested labels:** `task`, `lane:gui` (menu item and dialog) with `lane:main-man` (core function).
  **Needs owner:** nothing open except the assumptions marked above.

---

## Suggested order

E1, then E2 (both shape B1 and B2; the owner has answered most of their questions, see the open ones in each); A1 → A2 (reductus), A3 in parallel (BornAgain, the most direct input to F104), then B1 → B2, with B3 and C1
whenever someone has an hour. C2 to C4 wait for their triggers. D1 to D3 are quick answers from the owner.
