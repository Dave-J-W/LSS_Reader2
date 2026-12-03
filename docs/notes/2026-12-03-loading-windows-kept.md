# The loading windows stay beside the status bar's progress, for now

- **Date, who:** 2026-12-03, perf session, asked of the owner while finishing #398 ("Should the #295 loading
  windows go, now that the status bar shows the same progress?").
- **Answer (the owner):** "keep the loading windows for now, with your improvements". The windows that open
  over the selected scans while the SPEC file, Pilatus frames or MCA spectra are read, and during Analyze All
  (#295), stay. Their Abort stops those reads, as before. The status bar mirrors their count beside its own
  percent and Cancel (`statusprogress.MirroredDialog`, the window's `startProgress`), and frames are read ahead
  on threads first (`prefetchFrames`). Inside those loops the window still handles no other events, as before
  #398 (`docs/notes/2026-12-03-speed-progress-threads.md`, "Found by CI").
- **How it is known:** the owner, in the #398 session. Behaviour checked by
  `tests/test_gui_status_progress.py` (the mirror, Abort before and during the read-ahead, no events inside a
  frame read).
- **Numbers that changed:** none.
- **Open:** whether the loading windows go later is the owner's call. The status bar already shows everything
  they show.
