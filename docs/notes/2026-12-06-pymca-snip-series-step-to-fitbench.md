# PyMca's SNIP beside the reader's fit at low energies, and PyMca using the series step: left to fitbench

- **Date, who:** 2026-12-06, gidder (the owner's answer, relayed on #55 at 18:09Z, item 9)
- **Answer:** gidder's questions (the relay cites comments 147, 149 and 160; the background is in #352 and
  #357) were how PyMca's SNIP strip of 15 compares beside the reader's fit at low energies, and whether the
  PyMca option should use the series step. The owner: "leave them to fitbench testing". So neither is changed
  in the reader. If xrf-fitbench's grids show that one
  is better, the change is made in its `fitcore/` and synced here (`tests/tools/sync_fitcore.py`), like any fit
  change.
- **How it is known:** the owner's answer; nothing measured here.
- **Numbers that changed:** none.
