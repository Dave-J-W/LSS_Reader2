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
  save is not the main cause, so #413's choice of layout does not block this work.
- **Caveat:** the offscreen window cannot be made narrower than about 2534 px, so the canvases were larger than on
  a portrait monitor. The draw costs are more likely overstated than understated.

## Step 2 (#743): the partner areas in a worker, and blitted Fit check steps

- **(a) The partner areas** (commit f856ff60): `fitlines.partner_areas` runs unchanged in a worker
  (`procjob.partner_areas`; a process of its own when worker processes are on, else a thread). The window asks
  for the areas, draws the Fit check with panel (d) saying the partner's fit is running, and redraws the page once
  when they arrive. Settled, the partner areas, the Fit check's state, panel (d)'s data and texts and the tooltip are the same as
  before to the bit (`tests/test_gui_mca_partner_worker.py`; the picture itself is checked in (b)'s image tests).
  On the real seven-element scan of step 1 (same runs), the partner request now stalls the window 0.22 s, against
  1.0 s before. Stalls summed went from 4.25 to 3.76 s (save on) and from 3.73 to 3.18 s (save off), and the
  longest from 1.39 to 0.95 s and from 1.55 to 0.71 s. There is one stall more, the redraw when the areas arrive.
- **(b) The play steps, blitted:** since step 1 a play step drew only panel (b) and its pulls over the last full
  picture. It painted the area they covered and measured that area again at every step, and it drew the whole page
  when the area reached another panel's labels. Now, on the first step after a full draw, that area is painted with
  the figure's colour and the picture is kept as a background (`MplCanvas.draw_part`). Each later step restores the
  background and draws (b) and the pulls over it, and only their new area is checked against the other panels. A
  step that reaches them is still drawn whole. The positions stay where the last full draw put them, as in step 1.
  The live fits shown while Fit lines runs now take the same part redraw; before, each batch asked for a full draw.
- **Measured on the synthetic XFNTR series** (9 spectra, a canvas of about 1130 × 1090 px, the same state, best of
  the runs):

  | | Step 1's part redraw | Blitted |
  |---|---|---|
  | a step after the first | 0.068–0.075 s | 0.057–0.063 s |
  | the first step after a full draw | 0.10 s | 0.10 s |
  | the step whose (b) labels grow (spectrum 9) | 0.22 s (drawn whole) | 0.06 s; drawn whole (0.22 s) where its new labels reach (a) |
  | 8 steps in all | 0.66–0.83 s | 0.60 s |

  Step 1 checked the area (b) covered before as well as the one it covers now, so a step whose labels grew
  could reach (a) through the old area alone; the background already holds that area blank. The full draw of this
  page took 0.18 s. Most of a step's time is now the drawing of (b) itself: its ticks,
  labels, legend and points.
- **The look is the same:** `tests/test_gui_mca_check_blit.py` checks every step of a play against the page drawn
  whole where its panels are, into a renderer of its own, and the two are equal to the pixel. It does so on the
  synthetic series and on the seven-element scan; after the 1/2/4 panel switch, a resize and a pick by hand; and for
  the live fits.
- **Tried and not kept:**
  - Steps that follow the layout exactly. Each step would run the layout engine where it could move a panel, and
    draw the page whole when it moves another one. The constrained layout does not settle in one run after a large
    change (it measures the panels where they were), so for a few steps after the partner's redraw it kept moving
    the other panels by about 0.01 px, and each such step was a full draw. The play then took 1.36 s against 0.72 s.
  - Redrawing only panel (d) when the partner areas arrive. (d) gains its labels, ticks and title then, and the
    layout engine moves the other panels, so a (d)-only redraw would not look as a full one does. Trying it cost
    0.33 s against 0.23 s for the plain full draw. The arrival stays one full draw of the page, without the extra
    panels, which draw no partner.
- **Caveat:** as in step 1, a step keeps the last full draw's layout. A full draw at every step would place (b)
  differently where its labels change width: by 9 px at spectrum 9 of the synthetic series.
- **(b) on the real scan:** the play steps' summed time fell by about 14–18 %, each step staying under 200 ms.
  The stalls hardly moved (3.83 s with the save on, 3.12 s off; the longest 0.94 and
  0.64 s): what stalls now is the Fit check's full redraws (1.27 s over 5 stalls: live start, after the run,
  after the per-element stage, the partner's arrival), which this step does not touch.
- **From main before #821 to step 2:** stalls summed 5.9 → 3.8 s (save on) and 5.1 → 3.1 s (save off); the
  longest 1.8 → 0.9 s and 0.6 s. Next candidate: fewer or lighter full redraws of the Fit check.

## Step 3 (#743): the Fit check's redraws in turns of their own, built once

- **What stalled** (step 2, real scan, save off): Fit lines' first turn (the monitor rule, the plan, the element
  spectra, and the Fit check brought forward and built for the live start); a full draw of the Fit check run back
  to back with the first live fits' drawing; the end of the sum (the result applied, and the Fit check built again);
  and the per-element stage's redraw.
- **Three changes:**
  - the wait for a worker (`waitForTask`) handles the window's events once more before it hands a batch of live
    fits over, so that a full draw made in one pass and the live fits' drawing never run back to back;
  - the play's first step waits its gap (`MCA_CHECK_GAP_MS`) after the page's full draw too (`mcaCheckTick`);
  - the Fit check's redraw at the live start, with the page coming forward, and its redraw and play after the sum
    run in a later pass of the event loop (`mcaCheckLater`), each dropped when the run is stopped, a new run starts
    (live or with the recommended fit), the window closes, or, for the result's redraw, its fits or rows were
    replaced; if something fails while a result is taken, the Fit check is still redrawn; the result list and the
    spectra no longer each build the Fit check again as they take a result (`mcaCheckHolding`), at the end of both
    stages. The per-element stage's redraw stays in its own turn: its result panel would otherwise show the sum's
    rows beside the list's new ones while it waits.
- **Not changed:** what is drawn, saved or reduced, and the monitor rule. The canvas is still drawn whole 5 times a
  run: each of those pictures differs from the one before and is on show for a while (the live start until the
  first fit, the result during the per-element stage, the elements until the partner's areas come), so none was
  dropped. A part redraw after the per-element stage was not tried: its result panel takes other rows and panel
  (d) other words, and the layout moves with them.
- **Measured on the synthetic seven-element scan** (the heartbeat driver, save off, two runs each, a canvas of
  about 2534 px across):

  | | 40 spectra, main | 40 spectra, step 3 | 150 spectra, main | 150 spectra, step 3 |
  |---|---|---|---|---|
  | stalls | 5, 1.50 s | 5, 1.30 s | 6, 1.96 s | 6, 1.63 s |
  | the longest | 0.38 s | 0.31–0.32 s | 0.55 s | 0.33 s |
  | the Fit check's state built | 8 | 4 | 8 | 4 |
  | its full draws | 5, 1.17 s | 5, 1.17 s | 5, 1.17 s | 5, 1.16 s |

  Each stall is now one full draw of the Fit check (0.22–0.30 s here), or the per-element stage's end. On the
  synthetic scan the monitor rule and the Fit check's state take milliseconds. On a real seven-element scan they
  take longer; the real scan's totals before and after are in the pull request (#743).
- **What is left at the start:** the longest turn at Fit lines' start is now the monitor rule plus the element
  spectra, which run before the fits are handed to their worker. Going lower would need a pass of the event loop
  between the monitor rule and the plan, that is, Fit lines' first half made asynchronous; that is not done.

## Step 4 (#743): the SPEC file's Experiment read ahead when the file is opened

- **What step 0 found** (four heartbeat sections inside the monitor rule, `mcaDoubtApply`): on a real scan, almost
  all of the monitor rule's time at the first Fit lines or Sum All was `specExperiment`, that is, the session's first
  full reading of the SPEC file (`experimentNow(spec, None)`, `Experiment(spec)`): nothing on the MCA path had asked
  for the window's Experiment before. The rule itself (the elastic witness, `monitor_doubt`, the notes) takes a few
  ms. Later presses only look at the file's stat (`experimentNow` keeps its pair while the path, modification time
  and size are the same, or reads only what the file gained).
- **The change:** `openSpecFile`, once the file is accepted and loaded, starts that reading in a worker process of
  its own (`specWarmStart`: `procjob.read_experiment` by `procjob.start`, the house mechanism of Fit lines and the
  Fit check's partner areas; it takes the spare process and starts the next one at once) and goes on at once. A
  30 ms timer (`specWarmPoll`) takes the finished (key, Experiment) pair over as the window's own. The key has one
  source: `experimentNow`'s body is now `lss_core.experiment.experiment_now`, which the process calls. With worker
  processes off (Preferences, or `LSS_READER_PROCESSES=0`), `procjob.start` runs it on a thread instead. It is no
  task of the user's: no status-bar line, no Cancel, and it blocks no later Fit lines or Sum All. None is started
  when the window already holds a pair of the file (the same file opened again: that Experiment and its caches, the
  beam fits and the series, are kept and brought up to date at first use, as before) or when the timeline tab is on
  show at the opening (its own reading gives the pair).
- **The guards:**
  - through `experimentNow`, never around it: the pair taken over is `experimentNow`'s own, and `specExperiment`
    still calls `experimentNow(spec, held)`, so a file that grew or changed after the reading ahead is brought up to
    date as before;
  - dropped if stale: each reading ahead has a generation; opening another file or the same file again (as soon as
    the file is accepted, before its reading runs the event loop), or closing the window, moves it on, and a result
    whose generation is not the current one, whose path is not the open file's, or that finds the window's pair
    changed since it started (the timeline took one meanwhile) is dropped, never put over a newer pair, and never
    waited for;
  - nothing shared: the worker builds the object alone and hands it over once, finished;
  - the same arrays: in a new reading a scan's columns are views of one array. A plain pickle would send each as a
    copy of its own (the same values with other strides, which BLAS may sum in another order), so the process sends
    each view as its base, sent once, and where it lies in it (`procjob._ViewsKept`), and the pair arrives as a new
    reading holds it, strides included;
  - a press before the reading ahead is done: `specExperiment` waits for it, then takes it (what is left of a reading
    under way is not more than a new reading, plus, in a process, the pair sent back, and the worker needs nothing
    from the window's thread), rather than reading the file a second time beside it. A process that had to start
    without a spare waiting adds its start to that wait. A reading ahead that failed (or whose process ended without
    a result) is dropped and logged; the window then reads the file itself and says what is wrong, as before;
  - closing the window or opening another file drops it and stops its timer; a process still reading is ended (its
    watcher thread ends it: the window does not wait), a thread ends by itself.
- **Not changed:** what is read or reduced. Tests, with the reading ahead in a process and on a thread: the pair taken
  over holds what a new `Experiment(spec)` holds, bit for bit, strides included; a scan written after the reading
  ahead gives what a new reading of the grown file gives; the monitor rule's left-out spectra and its note are the
  same with and without the reading ahead, on a synthetic MCA scan with a Monc dip; and each guard above
  (tests/test_gui_spec_warm.py).
- **Measured on the synthetic seven-element scan:** its SPEC file is small, so its first reading takes well under a
  millisecond and the monitor rule's total hardly moves there. With the reading ahead, its `specExperiment` section
  is only the file's stat. The real scan's totals are in the pull request (#743).
- **Why a process, not a thread:** the reading ahead is a second parse of the file at opening (after the window's
  own). On a thread it shares the window's GIL: measured on a real scan, it lengthened the window's own work at the
  opening, started at once or a little later (then the scan plot's paint slowed while it ran). In a process of its
  own it holds its own GIL; the window's share is the start of the job and the loading of the pair sent back.
