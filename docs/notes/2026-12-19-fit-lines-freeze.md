# Where Fit lines freezes the window, and the first fix

- **Date, who:** 2026-12-19, gui man (#743, the owner's "and not freeze").
- **How it was measured:** `views/heartbeat.py`, a developer's instrument that is off unless `LSS_GUI_HEARTBEAT`
  is set. It runs a 20 ms timer on the window's thread. A gap over 200 ms (`LSS_GUI_HEARTBEAT_MS`) is a stall,
  charged to the named sections that ran in it. The summary holds per-operation totals only, never a timeline.
  The runs were Fit lines once on one real seven-element scan, with the per-element fits on and the automatic save
  on, then off. The step card is in the private trail (`card:` line of the pull request).
- **Before:** 7 stalls each run, 5.9 s in all with the save on and 5.1 s with it off; the longest was 1.8 s.
  Each operation's own time inside stalls (the summary's `self_s`; a stall can hold several operations):

  | Operation | Own time in stalls (s) |
  |---|---|
  | the result list's redraw after the per-element fits (`updateMcaInt`) | 1.4–1.5, one call |
  | the Fit check's canvas draws | 1.1, over 5 stalls |
  | the Fit check's state (`mcaCheckState`), nearly all one call of `fitlines.partner_areas` | 1.0 |
  | the automatic save (only when on) | 0.73 |
  | the monitor rule | 0.36 |
  | work outside any section: Qt's own layout and painting, and code not wrapped (unlabelled) | 0.3 |

  The Fit check's play timer keeps the thread about a fifth busy, in steps of well under 200 ms each, so it slows
  the window without single stalls.
- **The cause of the biggest one:** each row's tooltip in the result list asked `mcaElementsPaired` again. That
  digests every spectrum (`mcaElementsStale`), so one redraw did about rows × spectra digests, which grows as the
  square of the scan's length.
- **The fix (#743):** `updateMcaInt` finds the pairing once and hands it to every row's tooltip. The tooltips are
  unchanged; `tests/test_gui_mca_result_list_once.py` counts the calls and compares the tooltips. The redraw now
  takes 0.10 s. Stalls total 4.3 s (save on) and 3.7 s (save off), and the longest is 1.4–1.55 s. The
  operation with the largest own share of that longest stall is now a Fit check draw.
- **Next candidates, not done:** compute the partner areas off the window's thread (their call site is
  `mcaPartnerFits`), then cheaper Fit check play steps (blitting, or coalescing draws). A smaller case of the same
  per-row pattern: `updateMcaInt` still asks `mcaPymcaAligned()` once per row, which is cheap today. The workbook
  save is not
  the main cause, so #413's choice of layout does not block this work.
- **Caveat:** the offscreen window cannot be made narrower than about 2534 px, so the canvases were larger than on
  a portrait monitor. The draw costs are more likely overstated than understated.
