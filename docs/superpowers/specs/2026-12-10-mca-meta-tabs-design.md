# The MCA tab's meta tabs: Element checks and Alternative fits (#570)

**Owner, 2026-12-10, via gidder:** "Most of s41 and s42 should be available in the meta tabs of MCA, instruct GUI
man. Having alternative fits, as s42 compares, are useful in reader". gidder's figure list is on #570
(issuecomment-7598674043), seven groups with the private card panels they come from.

**The owner's answers, 2026-12-10 (menu):**
- Layout: **two sub-tabs**, "Element checks" (2 pages) and "Alternative fits" (5 pages), each with a page picker.
- The alternative fits run **on a button** ("Fit alternatives") for the spectra fitted; Fit lines stays as it is.

## What each page shows

Every page is drawn from what is kept in memory (no fit in the GUI): the per-element result `mcaElementsData`
(`lss_core.mcaelements_store.ElementsData`), Fit lines' rows `mcaIntData`, and, for Alternative fits, the
result of fitbench's `fitcore.shapes.fit_candidates_series`. The x axis is the MCA tab's x (frame, Qz or
energy). Each page names the method that made its numbers, and says "fit lines again for these spectra" where the
kept result is not of the spectra selected now (as the Elements page does).

### Element checks (gidder's 1 and 2)

1. **Elements against the sum.** Three panels along the scan, one trace per element in `ELEMENT_COLOURS`:
   - its centre less the sum's free centre (eV);
   - its FWHM (eV), with the sum's free FWHM as a black line;
   - its chi2/dof, with the sum's free chi2/dof as a black line, log y.

   A point whose fitbench words say "at its bound" or "pulled" gets an open marker, and its tooltip gives the words.
2. **Does the sum lose anything?** One panel along the scan, ±1 and ±2 bands:
   - (the 7 added − the sum's free fit) / the sum's free error, `(combined_I − total_I) / total_dI`;
   - (the sum's free fit − Fit lines' sum) / Fit lines' error, `(total_I − I) / dI` from `mcaIntData`;
   - the summing cost, the reduced chi2 excess of the sum minus that of the elements, on a right axis.

   The page shows only while it pairs with the rows on show (`mcaElementsPaired`).

The FWHM, centre and chi2/dof of each element and of the sum's free fit are kept in `ElementsData`:
- per element: `each[e]['centre']`, `['fwhm']` and `['chi2_dof']`, (P,) arrays;
- for the sum: `total_centre`, `total_fwhm` and `total_chi2`.

They are saved in the 'fluorescence elements' workbook rows as three more columns. Older rows have no such columns:
they read as NaN, and the pages say they need Fit lines again.

### Alternative fits (gidder's 3 to 7)

The candidate shapes are fitbench's: the Gaussian, Gaussian + low tail + step, and the three richer shapes of #565
(`kinds` and `names` of the result). One colour per shape, the same on every page.
3. **One point:** the point picked in the sub-tab's spin box, its spectrum and every shape over the window, log y.
   Under it, one residual panel per shape, `(data − fit)/σ` with a ±1 band. Each panel title gives:
   - chi2/dof with the band 1 ± √(2/dof);
   - r1 (0 ± 1/√n);
   - the runs-test z (0 ± 1);
   - even/odd (0 ± √(pairs/2));
   - the area against Fit lines' (%) and its stated error (%).
4. **Along the scan:** per shape:
   - its area against Fit lines' (%);
   - the same over its own scan median (%);
   - its chi2/dof.
5. **Shape against rate:** the tail's share and length against the summed rate (the shapes that have a tail), with
   the rate curve the fit uses.
6. **Misfit against counts:** for every point, chi2/dof and r1 against the line's top (counts), log x, with the
   noise bands.
7. **Fit health**, per shape:
   - the area's stated error (%), and the count of points where it is missing;
   - the share of points with a parameter at its bound;
   - the per-element gain test, when gidder's result carries it.

**Running:** the button "Fit alternatives" on the sub-tab runs `fit_candidates_series` in a worker process (as Fit
lines' jobs). It runs on the spectra Fit lines fitted, their raw sums, over Fit lines' window, with the summed rates.
- **Progress and stopping:** progress goes to the status bar, and the button reads "Stop" while it runs. Stopping
  keeps the points finished.
- **What the result is of:** the result is keyed like `mcaElementsData`, so it is drawn only for those spectra.
  It is kept in memory only, not saved or exported: these are diagnostics.
- **Before gidder's sync:** while `lss_core.fitcore.shapes` lacks `fit_candidates_series`, the button is disabled.
  Its tooltip says the tab waits for fitbench's `fit_candidates_series` (xrf-fitbench, gidder). The pages say the
  same and show no numbers. No stand-in numbers are drawn.

## Where things live

- **`lss_core/mcameta.py`** (new, GUI-free): the page series.
  - `element_checks(d, rows)`: the arrays for pages 1 and 2.
  - `alternatives_available()`.
  - `AlternativesData`, with `build_alternatives(cs, frames, key, fitlines_I)`: the arrays for pages 3 to 7 from a
    `CandidateSeries`.
- **`lss_core/procjob.py`:** `fit_alternatives_job(progress, x, ys, window, rates)` calls
  `fitcore.shapes.fit_candidates_series`, with progress and stop wired to the job's.
- **`views/mcameta.py`** (new): the pages as `mcacheck.Layout`s, grouped in two `PAGES` lists. Each sub-tab has a
  spin box (where the page uses a point) and a page picker (QComboBox). It is built by `makeMcaCheckPage` with a
  page list. Drawing goes through `views/plot.py` where it can, as the other pages do.
- **`mainwindow.py`:**
  - the two sub-tabs, shown only with the per-element fits on and a file of several elements, as the Elements page;
  - the button's job (`mcaFitAlternatives`) and the result `mcaAlternativesData`;
  - `mcaMetaState` (the state the pages draw), and clearing on a new file.

## Constraints

- No fit in the GUI. No edit under `lss_core/fitcore/`; the shapes come by gidder's sync.
- No private data in the repository or its tests: the tests use the synthetic seven-element file. Alternative fits
  are tested with a fake `fit_candidates_series` on `CandidateSeries`-shaped objects, named a test fake in the test.
- Tooltips carry the why (rule 9). MANUAL_NOTES has one line per sub-tab. COMPARISONS and OUTPUT_DECISIONS: only the
  three new workbook columns change output (an OUTPUT_DECISIONS row).
- Rule 16: the pages show fits; they make none. The Element checks pages get a private real-data test (drawn without
  error on the owner's seven-element scans, and the series finite where the elements are). The alternative fits'
  real-data test is gidder's, with the sync.
