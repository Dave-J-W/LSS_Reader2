# The MCA tab's meta tabs: "Element checks" and "Alternative fits" (#570)

- **Date, who:** 2026-12-10, GUI manager (asked by the owner, via gidder).
- **The owner's words:** "Most of s41 and s42 should be available in the meta tabs of MCA, instruct GUI man. Having
  alternative fits, as s42 compares, are useful in reader". s41 and s42 are gidder's private study cards. Their
  figure list, by group, is on #570. Nothing of their contents is repeated here.
- **The owner's menu answers:**
  - **two sub-tabs**, "Element checks" (two pages) and "Alternative fits" (five pages), each with a page picker;
  - the alternative fits **run on a button**, "Fit alternatives", for the spectra Fit lines fitted. Fit lines
    stays as it is.

## What the pages show, and how each number is made

No page makes a fit. Every number is one the fits already gave: the per-element result (`mcaElementsData`), Fit
lines' rows (`mcaIntData`) or fitbench's candidate shapes. The x axis is the MCA tab's (frame, Qz or energy). Where
the energy or Qz does not vary, the page uses the frame, and its axis label says so. Each page names the method
that made its numbers. A result kept for other spectra is not drawn: the page says "fit lines again for these
spectra", and its tooltip says why. The series are made in `lss_core/mcameta.py` (GUI-free) and drawn by
`views/mcameta.py`.

**Element checks** (`mcameta.element_checks`). Shown with the per-element fits on and a file of several elements,
as the Elements sub-tab is.
1. *Elements against the sum.* One trace per detector element (elements 1 to 7), three panels:
   - its fitted centre less the sum's free centre, in eV (fitbench's `centre_offset` × 1000);
   - its FWHM in eV, with the sum's free FWHM in black;
   - its reduced chi2 (log y), with the sum's in black and a line at 1.

   A point is drawn open where fitbench's words for it begin "at its bound" or "pulled". Hovering over it gives the
   words.
2. *Does the sum lose anything?* Two traces, with ±1 and ±2 bands:
   - (the 7 elements added − the sum's free fit) / the free fit's error: `(combined_I − total_I) / total_dI`;
   - (the sum's free fit − Fit lines' sum) / Fit lines' error: `(total_I − I) / dI`, with I and dI columns 3 and 4
     of `mcaIntData`.

   On a right axis: fitbench's summing cost, the reduced chi2 excess of the sum minus that of the elements. A
   division by zero or by NaN gives NaN, and it is not drawn.

The centres, FWHMs and chi2s are kept in `ElementsData`: per element `each[e]['centre']`, `['fwhm']` and
`['chi2_dof']`; for the sum `total_centre`, `total_fwhm` and `total_chi2`. They are saved as three more columns of
the 'fluorescence elements' workbook rows, so a reopened result draws without fitting again (the `OUTPUT_DECISIONS`
row of 2026-12-10, "Workbook: Data up to 10 values"). An older 7-column row reads with them NaN (`missing`), and the
pages then say the saved result has no centres or widths and needs Fit lines again. After a reopen, fitbench's words
and the summing cost are not there, as the workbook does not keep them: no point is open and the cost is not drawn.

**Alternative fits** (`mcameta.AlternativesData`, made by `build_alternatives` from fitbench's result). The button
runs `lss_core.procjob.fit_alternatives_job` in a worker process, as Fit lines' jobs run. Its input: the raw summed
counts of the chosen elements at each point Fit lines fitted, over Fit lines' window, with the summed rate (Mcps)
where it is known. Progress shows in the status bar. Stop keeps the points finished, and the status bar's Cancel
tooltip says so; the rest are NaN and not drawn, and the titles say "stopped after k of P points". If the result does
not come back within `procjob.SOFT_STOP_S` (10 s) of Stop, the job is ended and nothing is kept, with a message
saying so. A point fitbench gives no fit for without a Stop is said as "no fit at k of P points", not "stopped". All
selected spectra must share one energy axis, as for Fit lines. Closing the window ends a running job at once. The
result is kept in memory only, keyed to its spectra like `mcaElementsData`. One colour per shape
(`plotstyle.SHAPE_COLOURS`), the same on every page.

3. *One point*, the point picked in the spin box: its spectrum and every shape's model over the window, log y.
   Under it, one panel per shape of (data − fit) / σ with a ±1 band. Each panel's title gives five numbers, each
   with its noise band:
   - chi2/dof, 1 ± √(2/dof);
   - r1, 0 ± 1/√n;
   - the runs test's z, 0 ± 1;
   - fitbench's even and odd excess chi2 about the line's centre, 0 ± √(pairs/2);
   - the area against Fit lines' I and its stated error.
4. *Along the scan*, per shape:
   - its area against Fit lines' I, in %: `100 · (area / channel width · norm) / I − 100`, where `norm` takes raw
     counts to the units Fit lines fitted;
   - the same area over its own median along the scan, in %;
   - its chi2/dof.
5. *Against the rate:* the four rate parameters (`RATE_PARAMS`: tail share, tail length, step over peak, broad
   share) against the summed rate. A point is open where its parameter sits at its bound. Fitbench's curve against
   rate (`rate_curve`) is drawn as a line where it gives one.
6. *Against counts:* chi2/dof and r1 against the line's top (counts), log x, with their noise bands.
7. *Fit health*, per shape:
   - the median stated error, in %;
   - the points with an area but no stated error;
   - the share of points with a parameter at its bound.

## Fitbench's interface, and until the sync

All the fitting is fitbench's (xrf-fitbench `fitcore/`, vendored here as `lss_core/fitcore/`, never edited here).
The pages use:
- `lss_core.fitcore.shapes.fit_candidates_series(x, ys, window=, rates_mcps=, progress=, stop=)`, which returns a
  `CandidateSeries` (`kinds`, `names`, `points`, `sum`, `seconds`, `rate_curve`);
- its `rate_curve`, the curve against rate behind page 5;
- `fit_element_gains`, the per-element gain test for page 7, still to come: page 7 says it waits for it.

These come with gidder's sync, which is not here yet. Until then `mcameta.alternatives_available()` is False, and
the button "Fit alternatives" is disabled. Its tooltip and the five pages say the tab "waits for fitbench's
fit_candidates_series (xrf-fitbench, gidder's sync)". The pages draw no numbers: no stand-in is made.

## How it is known

- **Tests (synthetic, public):**
  - `tests/test_mcameta.py`: the series by hand, the kept columns, old rows, the job, Stop and the import states;
  - `tests/test_gui_mca_meta.py`: both sub-tabs, all seven pages, the button, Stop, a stale selection, and the
    disabled state without fitbench's function, with a test fake of `fit_candidates_series`;
  - `tests/test_gui_mca_elements.py`, `tests/test_workbook.py`: the workbook columns;
  - `tests/test_procjob.py`, `tests/test_gui_status_progress.py`: the soft stop and its tooltip.

  The seven-element data are `tests/synthetic/mca_elements.py`.
- **Real data (rule 16):** `tests/test_private_mca_elements.py::test_the_element_checks_pages_on_the_first_listed_scan`.
  It runs Fit lines on the owner's first listed seven-element scan, draws both Element checks pages with no
  exception, and checks that each element's centre offset, FWHM and chi2 are finite wherever it has an I. It is
  run with `pytest -m private` on the owner's PC; its result goes in the pull request. The Alternative fits'
  real-data test is gidder's, with the sync.
- **Numbers that changed** (rule 1): only the workbook's three new columns (`OUTPUT_DECISIONS`, 2026-12-10). The sum,
  the per-element I and dI, and every export are unchanged. Two side effects, in the same row: the Plot tab's
  'other' workbook save now keeps up to 10 columns of a file (was 8: `MAX_VALUES` is shared), and a reopened
  per-element result now restores the centre offsets, so the Elements page titles show "centre ±N eV" after a
  reopen as they do after the fit (before, none).
