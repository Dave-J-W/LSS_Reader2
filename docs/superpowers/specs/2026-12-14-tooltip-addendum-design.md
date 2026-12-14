# The manual's Addendum: short tooltips, the explanations in one place (design)

**Date:** 2026-12-14. **Lane:** gui. **Status:** approved by the owner (design and sections), spec awaiting review.

## The owner's request

"Please plan a manual addendum that holds the majority of the tooltip text. The tooltips themselves get a new brief
description (one sentence or less) and a pointer to the addendum entry for more info like "See 'fit lines' in
Addendum". The addendum would also be like a glossary."

The owner's answers to the design questions (2026-12-14):
- **Where it opens:** "Keep it alongside the documentation, in that menu, and a window in the reader". That means
  Help › Addendum…, next to Help › Documentation, opening a window inside the reader.
- **Which tooltips change:** only the long ones.
- **Entries:** one entry per control.
- **F1:** pressing F1 over a control opens its entry.
- **The pointer's words:** "an example, not the literal text".
- **Sections:** "all controls need to belong to a section, like gid reduction or Pilatus image viewing or MCA spectra
  viewing or reflectivity reduction". The 14 sections below were approved.

## Why

Today the tooltips carry the whole explanation (AGENTS.md rule 9, "explain in tooltips, not on screen"). Of about 830
controls with a tooltip, the median tooltip is 72 characters, 314 run over 150, and the longest is about 2000. A long
tooltip is hard to read, vanishes when the mouse moves, can't be searched, and can't be read away from the control.
The Addendum keeps the explanation and moves it where it can be read, searched and linked.

## What the user sees

1. **The tooltip.**
   - A long tooltip becomes one short sentence (or less) saying what the control does. A pointer then names the
     control's Addendum entry and its section.
   - The pointer's words fit each control, for example "More: 'Fit lines' (Fluorescence line fits) in the Addendum,
     F1". It is always short and always names the entry.
   - Tooltips that are already short stay as they are, with no pointer.
2. **Help › Addendum…** opens the Addendum window. The menu item sits next to Help › Documentation, in the main window
   and in the Experiment layout window; the latter gains a Help menu for it.
3. **The Addendum window:**
   - a search box above a tree of the 14 sections, each section's entries alphabetical inside it;
   - the chosen entry's text on the right: its title, its section, where the control is (window › tab › group), the
     explanation, and the other sections that use it ("also used in");
   - links between entries that open the linked entry;
   - non-modal: one window that stays open beside the work, raised again if already open.
4. **F1.** Hover over a control, or give it focus, and press F1: the Addendum opens at that control's entry.
   - A control without an entry opens the entry of the nearest parent that has one, or the window at its top.
   - Menu items carry the pointer in their tooltip only, because F1 can't tell which menu item is pointed at.

## The sections

Each control belongs to exactly one section, named by the work it serves. A control that several kinds of work use is
placed in the one it serves most, and its entry lists the others under "also used in".

| # | Section | Holds, for example |
|---|---|---|
| 1 | Opening files and the session | open, the scan list, preferences, panes, the workbook, saving |
| 2 | SPEC scan plots and alignment | SpecPlot, alignment and height scans |
| 3 | Pilatus image viewing | frames, colour scale, ROIs, absorbers |
| 4 | Reflectivity reduction | boxes, normalisation, patching, export |
| 5 | GID reduction | the map, patching, column response |
| 6 | Line and area cuts | the cut dialog, cuts' export |
| 7 | GISAXS, GIXOS and diffuse scattering | the GIXOS and diffuse pages |
| 8 | MCA spectra viewing | calibration, log, offset, files from disk |
| 9 | Fluorescence line fits | Fit lines, presets, per-element fits, XFNTR, EXAFS |
| 10 | Burn tests, dynamics and dose | the burn dialog, Dynamics, dose |
| 11 | Timeline and comparing results | the timeline tab, Compare |
| 12 | Plots and plot options | residuals above fits, Plot and 2D Plot tabs, plot options |
| 13 | Scripts, tools and studies | the script pane, Tools, Studies |
| 14 | Glossary | the terms of `docs/manual/glossary.md` |

The workflow map (`docs/gui/workflows.yaml`) already ties most controls to workflows; its workflows map onto these
sections (for example `gid` and `burn-gid` → 5 and 10, `xfntr` and `exafs` → 9). That map gives each control's
first-guess section and its "also used in".

## Design

### The source of truth: `docs/manual/addendum.md`

One Markdown file, readable on GitHub, parsed by the program. Its layout:

```markdown
# Addendum

## 9. Fluorescence line fits

### Fit lines
<!-- key: mca.fit-lines; controls: mcaFitLinesPushButton; also: 10 -->
*Main window › MCA tab › Fit options*

The explanation, as long as it needs to be. Links to other entries are [Background source](#mca.background-source).
```

- **Section headings** are `## <n>. <name>`; **entry headings** are `### <title>`.
- **The comment line** carries:
  - the entry's **key**: a stable id that tooltips and F1 use; titles may change, keys don't;
  - the **objectNames** of its controls. Usually one; several only when the same control repeats, such as the
    Experiment layout's copy of a main-window control;
  - **also**: the other sections' numbers.
- **The italic line** is where the control is.
- **The glossary terms stay in `docs/manual/glossary.md`.** Its manual-chapter links keep working, and the window reads
  it as section 14.
- `lss_core/addendum.py` (no Qt) parses both files into entries `{key: Entry(title, section, where, controls, also,
  markdown)}`. A malformed entry is reported by the test (below), never by a crash: at run time the parser skips what
  it can't read and logs it.
- The packaged build carries both files: two lines in `packaging/lss_reader.spec`.

### The tooltip helper

`views/addendumtip.py`:
- **`tip(widget, short, key, more=None)`:**
  - sets the tooltip to `short` plus the pointer;
  - the pointer is `more` when given, else a standard form built from the entry's title and section;
  - sets the widget's dynamic property `addendum` to `key`, for F1.
- It works for QWidget and QAction.
- An unknown key raises in tests and logs at run time; the window still opens.
- One helper means one place for the pointer's form, and one place where the test can see every key used.

### F1

- An application-wide event filter, installed by `LSS_Reader.create_app` (so it serves every window and dialog), takes
  F1. It finds the widget under the cursor, else the focus widget, and walks up the parents to the first one with an
  `addendum` property.
- It then opens (or raises) the Addendum window at that entry. Without such a parent, F1 opens the window at its top.
- It replaces nothing: the reader binds F1 to nothing today (to be checked in the plan's first task).

### The window

`views/addendumwindow.py`, an `AddendumWindow(QWidget)`, is one instance per application:
- a QLineEdit for search, matching titles and text, case-insensitive;
- a QTreeWidget of sections and entries;
- a QTextBrowser showing the entry (`setMarkdown`, Qt 5.15). Its `anchorClicked` signal opens linked entries.

`show_entry(key)` selects and shows an entry. Help › Addendum… in both windows calls the same module-level `open()`.

### The move, in tranches

The text moves one area at a time. Each tranche is one commit with its tests:
1. The machinery: the parser, the helper, the window, F1, the Help menu items, the test, and the empty sections. The
   glossary shows as section 14. The first entries are the MCA Fit options panel, written since #636 (the MCA fit
   presets issue) and already in a tips module.
2. The main window, tab by tab: SpecPlot, Frames/Pilatus, Reflectivity and Ref Patch, GID, MCA and Fit lines, Burn
   test, Dynamics, Timeline, Plot / 2D Plot.
3. The dialogs: cut dialog, Preferences, plot options, error contributions, the burn dialog.
4. The Experiment layout's pages, five experiments: these reuse the main window's entries where the control is the
   same idea.
5. The Tools and Studies windows.

**In each tranche:**
- Every tooltip over the limit gets an entry holding its full text, edited only so that it reads on its own.
- Its tooltip becomes the short sentence plus the pointer.
- **Nothing of the explanation is lost.** The tranche's review compares each moved tooltip's old text with its
  entry. The old text comes from `tests/tools/dump_tooltips.py` run at the tranche's base. The tranche's report lists
  any sentence dropped as no longer true, and why.

## Testing

`tests/test_addendum.py`, in the quick suite:
- **Parsing:** every entry has a key, a title, a section from the 14, and where it is; keys are unique; links point
  at existing keys.
- **Coverage:** build the main window, the Experiment layout window and the dialogs, as `tests/tools/dump_tooltips.py`
  does. Then:
  - every `addendum` property names an existing key;
  - every entry's controls exist;
  - every tooltip over the limit (one sentence, about 150 characters, pointer excluded) is in a baseline file
    `tests/addendum_long_tooltips.json`, which **only shrinks**, like the crash baselines (AGENTS.md rule 4). It is
    regenerated with `LSS_UPDATE_ADDENDUM=1`, never edited by hand.
- **The window:** opens offscreen; search filters; `show_entry` shows the text; a link click moves to its entry.
- **F1:** a key press over a control with a key opens its entry; over one without, the window's top.
- Every GUI test asserts `recorder.exceptions == []`.

`tests/tools/dump_tooltips.py` (`docs/manual/controls.md`) gains two columns, "Section" and "Addendum entry". It is
regenerated only before a release (rule 11).

## Rules and docs

- **AGENTS.md rule 9** becomes, in the owner's words, a short tooltip with the explanation in the Addendum. Main man
  keeps AGENTS.md and is asked on #55 to word it.
- `docs/MANUAL_NOTES.md` gets a line for Help › Addendum… and F1. `docs/manual/README.md` links the Addendum. The
  user's manual chapters link entries where they now quote tooltips.
- A note, `docs/notes/2026-12-14-tooltip-addendum.md`, records the owner's answers.

## Fitting with the manual (owner, 2026-12-14)

The owner: "Addendum and manual will need to be integrated sensibly once manual is written. Plan for that but do not
write manual in this task." So this task builds the hooks the manual will use, and writes no manual text.

**Who says what.**
- The manual's chapters (`docs/manual/01_window.md` … `14_troubleshooting.md`) explain how to do a piece of work, in
  order: open, reduce, check, export.
- The Addendum explains each control: what it does, why, where its numbers come from, and its caveats.
- Neither copies the other; each links to the other. One glossary serves both (`docs/manual/glossary.md`, section 14).

**The hooks built now:**
1. **Each section names its manual chapters**, in the section's comment line (`<!-- section: 9; manual:
   08_fluorescence.md -->`). The window shows them as links under the section's title. A link opens the chapter as
   Help › Documentation opens the quick start: the local file, or its GitHub page from a packaged build.

   | Section | Manual chapters |
   |---|---|
   | 1 Opening files and the session | 01_window.md, 11_saving.md |
   | 2 SPEC scan plots and alignment | 03_specplot.md |
   | 3 Pilatus image viewing | 04_frames.md, 02_normalisation.md |
   | 4 Reflectivity reduction | 05_reflectivity.md |
   | 5 GID reduction | 06_gid.md, gid_patching.md |
   | 6 Line and area cuts | 07_cuts.md |
   | 7 GISAXS, GIXOS and diffuse scattering | 07_cuts.md, 04_frames.md |
   | 8 MCA spectra viewing | 08_fluorescence.md |
   | 9 Fluorescence line fits | 08_fluorescence.md |
   | 10 Burn tests, dynamics and dose | 09_burn_tests.md |
   | 11 Timeline and comparing results | 10_timeline_compare.md |
   | 12 Plots and plot options | 12_plots.md |
   | 13 Scripts, tools and studies | 13_scripts_tools.md |
   | 14 Glossary | glossary.md |

2. **Each entry has an anchor** named by its key (`<a id="mca.fit-lines"></a>` before its heading). A manual chapter
   can then link straight to it (`addendum.md#mca.fit-lines`), on GitHub and in the window.
3. **A link check**, in `tests/test_addendum.py`, over every Markdown file in `docs/manual/`:
   - every link into `addendum.md#<key>` names an existing key;
   - every manual chapter a section names exists.

   It passes today, with few links, and keeps the two in step as the manual grows.
4. **The window opens linked chapters.** It resolves a link to a manual chapter, so the manual's chapters can later
   be shown in the reader through the same window, if the owner wants that.

**Later, in its own issue (not this task):** when the manual is written or rewritten, a pass over its chapters will:
- replace quoted tooltip text with links to the entries;
- add a "see the Addendum" line where a chapter walks through a tab;
- check the section-to-chapter table against the final chapters.

This task files that issue when its first tranche lands.

## What it does not do

- It changes no number and no behaviour of any control.
- It doesn't rewrite the explanations: they move. Where one is wrong, the tranche says so and fixes it in its own
  commit.
- No translations, no images inside entries for now (the manual's chapters keep the figures).

## Open points for the plan

- **F1 conflicts:** check that nothing in the reader binds F1 now.
- **Section placement:** draft each control's section from the workflow map; where the map has no entry, place it by
  its tab. The final placement is checked in each tranche's review.
- **The limit:** "one sentence or less" is checked as about 150 characters with at most one sentence end. The plan
  fixes the exact test.
