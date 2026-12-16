# The manual's Addendum: short tooltips, the explanations in one place

- **Date, who:** 2026-12-14, GUI manager (asked by the owner, #647: the issue for the manual's Addendum).
- **The request (owner):** "Please plan a manual addendum that holds the majority of the tooltip text. The tooltips
  themselves get a new brief description (one sentence or less) and a pointer to the addendum entry for more info
  like "See 'fit lines' in Addendum". The addendum would also be like a glossary."
- **Answers (all owner, 2026-12-14):**
  - Where it opens: "Keep it alongside the documentation, in that menu, and a window in the reader": Help › Addendum…,
    next to Help › Documentation.
  - Which tooltips change: only the long ones.
  - Entries: one per control.
  - F1: pressing F1 over a control opens its entry.
  - The pointer's words: "an example, not the literal text".
  - Sections: "all controls need to belong to a section, like gid reduction or Pilatus image viewing or MCA spectra
    viewing or reflectivity reduction"; the 14 sections of the design were approved.
- **What follows:** AGENTS.md rule 9 now says: a tooltip is one short sentence or less, set with
  `views.addendumtip.tip(widget, short, key)`, the explanation in the control's Addendum entry.
  `tests/test_addendum.py` fails on a new tooltip longer than one sentence or 150 characters; the older ones are
  listed in `tests/addendum_long_tooltips.json`, which only shrinks as the text moves (a baseline row that has become
  short only warns, so another session's shortening keeps CI green).
- **How it is known:** the answers are the owner's words in the design
  (`docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md`); the coverage by `tests/test_addendum.py` (run);
  the baseline count is whatever the file holds.
