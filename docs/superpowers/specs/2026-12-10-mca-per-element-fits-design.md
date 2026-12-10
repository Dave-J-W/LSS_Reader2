# Fitting the seven elements of the MCA detector and their sum: design

**Status:** approved by the owner, 2026-12-10 ("Build from it"), with the open points answered (below).

## The request and the owner's answers

The owner, 2026-12-09: "We will be fitting all the 7 element MCA spectra as well as their sum. This requires some
planning for data handling, plotting, and interfacing."

Menu answers, 2026-12-09:
- **Which result:** "1 and 2". The sum's fit stays a result, and the seven per-element intensities combined are a
  second result. Each element's fit is also a check on the others.
- **How an element's fit relates to the sum's:** "Leave to fitbench". The method is xrf-fitbench's. The reader
  asks for "these seven and their sum" and shows what comes back.
- **Views:** all four (spectra overlaid, result per element, a Fit check grid, ratio to the sum), with "on/off
  options for most of these".
- **Element selector:** on the MCA tab, saved per SPEC file. Preferences keeps the default.

## What the program does today

The full survey, with file and line references, is in the shared notes: `me7-per-element-inventory.md`.

- **Reading:** the text reader gives seven consecutive blocks per point. Each block has its own channel number,
  calibration (`#@CALIB`) and times (`#@CTIME`).
- **Summing:** `fitcore.fluorescence.combine_channels` adds the chosen elements' counts as they are read. It takes
  the monitor, times, Q, energy and calibration from the first chosen element.
- **Choosing elements:** the `mca_channels` preference (empty means all seven) is global, set in Preferences only.
- **Fitting:** Fit lines (`mcaFitLines` → `procjob.fit_line_series`) fits one summed spectrum per point.
- **Storing:** results go into `mcaIntData` and a workbook kind `'fluorescence'`, which holds at most 8 columns
  (`workbook.MAX_VALUES`).
- **Exporting:** the `_flu*.txt` files hold x, I and dI only.
- **Nothing per element** is fitted, stored or drawn yet.
- **Data:** no public data has seven elements. NX school has no MCA files at all. The real seven-element runs
  (EXAFS, XFNTR) are private.

## Design

### 1. Data: the seven spectra kept apart (`lss_core/mcaelements.py`, new, GUI-free)

- **`ElementSpectra`** holds one scan's spectra as they were read:
  - `counts`: points × elements × channels;
  - per point: monitor, times, Q and energy;
  - per element: its number, its calibration and its times.
- **`sum(elements)`** gives what `combine_channels` gives now, the same numbers to the last digit. A test checks
  this, so the summed path cannot change.
- **Calibration:** an element whose calibration differs from the others' says so, and the sum is put on one
  energy axis. Whether to align before summing is fitbench's question; the reader only reports the difference.
- **Errors:** Poisson per element, and the sum's error from the counts. This is the reader's own reduction, as now.
- **Lane:** main man owns the core readers. The reading itself does not change; this is a new view of what it
  reads. Main man agreed (2026-12-10) on four conditions:
  - no Qt or `views` import in `lss_core`;
  - the sum test is exact: the same dtype, `array_equal` with `combine_channels`, not `allclose`;
  - nothing is edited under `lss_core/fitcore/`;
  - each element keeps its own live and real time, ICR, OCR and any dead-time numbers the file gives, next to its
    spectrum. Each element's energy scale shifts with its own count rate, so fitbench needs these to align the
    elements before it sums them.
- **Gidder's fields (2026-12-10),** checked on 180 real seven-element energy scans:
  - `element`: 1-based as the macro writes `#@CHANNEL`; 1 is the centre (D49).
  - `calib`: points × elements × 3, from `#@CALIB`.
  - `ctime`: points × elements, from `#@CTIME`. It is the preset count time; these files have no live time, so
    nothing is named live time.
  - From `#@DCT a b f flag`, one line per `#S` block, keyed by its block (never by counting lines):
    - `good_events_cps` (a): a one-second sample of the point, not its rate;
    - `all_events_cps` (b): 0 in every real file, stored as NaN ("not recorded"), never as a rate of 0;
    - `dt_factor` (f): the Xspress3's dead-time factor, already multiplied into the counts when the flag is on;
    - `dtc` (flag).
  - Per point:
    - `monc` and `monp`; the old parser stores the second as `Monb`;
    - `q` and `energy`;
    - `mca_point`, 0-based in file order, beside the reader's 1-based frame.
  - `present`: points × elements. All seven slots are kept.
  - `rate()`: S/(f·ctime), points × elements, the element's counted rate. The sum's rate is the sum over elements.
  - `counts_raw()` = counts/f: the counts are already × f, so a channel's honest variance is f²N.
  - `#@DCT` is read by `mcaelements` itself, from each block's header lines. `mca_routines` stays unchanged.
- **`fit_elements` (§2) takes, after gidder:**
  - `options['method']`, with a method field in `combined`;
  - per-element energy shifts (keV, per element and point) and the per-element rate;
  - `each` per element: centre, FWHM, height/area with its error, χ²/dof, dof and background;
  - `flags` per element: the element's centre minus the area-weighted mean, and the "summing cost", the total's
    χ² excess against the seven elements' added together.
  - The way of combining is not decided. Gidder's step 3 compares four ways on all the real scans, then the owner
    chooses.

### 2. The fit: one call to fitbench

The reader calls one function, which xrf-fitbench provides in `fitcore/` and the reader vendors:

    fit_elements(spectra, total, options) -> ElementsFit
      spectra: per element, the series of points (as fit_line_series takes now)
      total:   the sum's series
      ElementsFit.total:     the sum's fit (the result the reader has today)
      ElementsFit.each:      one fit per element (heights, errors, and whatever the method fits per element)
      ElementsFit.combined:  per point, the seven intensities combined, with its error and how it was combined
      ElementsFit.flags:     per element, why it disagrees, if it does (dead time, a bad element, a calibration)

- **The method is fitbench's:** seeded from the sum or independent, how the seven are weighted, and what counts
  as a disagreement. The reader stores and draws whatever comes back and adds nothing of its own.
- **Until fitbench delivers it:** a stand-in in the reader fits each element with today's `fit_line_series`, and
  `combined` is the plain sum of the seven heights with their errors in quadrature. It is labelled "stand-in" in
  every view and file, and it does not ship to users (rule 16). The GUI work can go ahead with it.
- **Real data first (rule 16):** fitbench's method ships only after a test on a real seven-element run (`private`).
  A synthetic seven-element generator (below) is for the GUI tests only.
- **An issue on xrf-fitbench** asks for `fit_elements` with this interface. The supervisor manages it.

### 3. Results and storage

- **What the window keeps:** `mcaIntData` keeps the sum's result, as now. A new `mcaElementsData` keeps, per
  point, the combined result and the seven per-element intensities with their errors and flags.
- **Workbook:**
  - the sum stays the kind `'fluorescence'`, unchanged;
  - a new kind `'fluorescence elements'` holds one row per point and element (frame, Qz, energy, element, I, dI,
    flag), plus the element "combined". This long form avoids the 8-column limit;
  - the recipe records the elements used and the method, so a remake makes the same thing.
- **Exports:**
  - `_flu.txt` stays the sum;
  - `_flu_combined.txt` (x, I, dI);
  - `_flu_elements.txt` (x, then I and dI for each element).
  - Each file's header names the elements and the method, stand-in or fitbench.
- **Number check:** the legacy and reflectivity goldens are untouched (rule 3). The sum's numbers are unchanged
  (the test in §1). A new row in `docs/OUTPUT_DECISIONS.md` records the new result.

### 4. Views, each with an on/off switch

The switches go in one row on the MCA tab, saved per SPEC file: "Elements", "Sum", "Combined" and "Ratio". Each
view below says what they do there.

1. **Spectra overlaid** (the pyqtgraph spectra panel): one point's seven spectra in seven fixed colours, with the
   sum on top in black.
   - "Elements" shows or hides the seven.
   - With many points selected, only the point picked in the list shows its seven elements; the others show
     their sum, as now (owner, 2026-12-10: "One picked point").
2. **Result per element** (the integrated pane, matplotlib through `views/plot.py`): the line intensity against Qz
   or energy.
   - The sum: points, as now.
   - The combined result: hollow points.
   - The seven elements: thin markerless lines in their colours.
   - "Elements", "Sum" and "Combined" switch each on or off.
3. **Fit check grid** (a new Fit check page, "Elements"): eight small panels, the seven elements and the sum. Each
   shows the picked point's spectrum, its fit and its pulls, with the element's flag in its title. A click on a
   panel opens it in the existing large view (b).
4. **Ratio to the sum** (a panel under the result per element, shown when "Ratio" is on): each element's intensity
   divided by the sum's, against Qz or energy (owner, 2026-12-10: "Divide element by sum").
   - Each element lies flat at its own share, near 1/7 for a full set. An element that drifts, saturates or dies
     stands out.

**Element colours:** seven fixed colours, the same in every view. The reflectivity scan colours belong to scans, so
the elements get a palette of their own, checked for colour-blind contrast.

### 5. Controls on the MCA tab

- **Element selector:** a row of seven tick boxes plus "All" and "Centre", beside Fit lines.
  - It is saved per SPEC file in its workbook (Settings).
  - The Preferences entry `mca_channels` becomes the default for a new file.
  - The tab shows which elements are in use, which it does not today (`docs/gui/inventory.md`).
- **Fitting:** Fit lines fits the sum and each chosen element, all in the existing worker process with progress and
  Cancel. Sum All, Fit, and the scripts (`Experiment.fluorescence(channels=)`) take the selection.
- **What a change of selection does:** it re-sums and redraws from the elements already read, without reading
  the file again.
- **Tooltips** say what each control does (rule 9). `docs/MANUAL_NOTES.md` gets an entry, and the GUI inventory
  and the ngui layout get the new controls (they are checked).

### 6. Tests and data

- **A synthetic seven-element generator** goes in `tests/synthetic/mca.py`, based on the single-spectrum one. Its
  elements differ in gain (share of the counts) and in calibration offset, and one element can be dead or
  saturated. It is for the GUI and storage tests only.
- **The sum's numbers:** `ElementSpectra.sum` equals `combine_channels` for every file in the tests.
- **GUI tests:**
  - each view and switch;
  - the selector, saved and restored per file;
  - the workbook round trip of the new kind;
  - the exports.
- **Real data (rule 16):** a `private` test on one real seven-element run, run on the owner's PC or the PC runner.
  It checks that the per-element view and storage make sense on real counts.

### 7. Who does what, in order

1. Main man is told; gui man writes `lss_core/mcaelements.py` and the sum test (a small PR).
2. gui man opens the issue on xrf-fitbench for `fit_elements`. Fitbench (supervisor, gidder) designs the method on
   real data.
3. gui man builds, on the stand-in: the selector on the tab, storage, exports, then the four views with their
   switches (one PR per piece).
4. When fitbench's `fit_elements` arrives, it replaces the stand-in, and the `private` test runs. Only then does
   the per-element result reach users. Until then the new views are behind a preference that is off by default.

## The owner's answers to the open points (2026-12-10)

- **Default view:** "Sum + combined only". The elements are hidden until "Elements" is ticked.
- **Ratio:** "Divide element by sum".
- **Overlay:** "One picked point".
- **The design:** "Build from it".
