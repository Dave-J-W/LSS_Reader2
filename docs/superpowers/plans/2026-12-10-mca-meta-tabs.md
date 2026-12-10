# The MCA meta tabs (Element checks, Alternative fits) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** two new MCA sub-tabs, "Element checks" (2 pages) and "Alternative fits" (5 pages), drawn from kept results;
the alternative fits run on a button through fitbench's `fit_candidates_series`.

**Architecture:** GUI-free series in `lss_core/mcameta.py`; pages as `mcacheck.Layout`s in `views/mcameta.py`, grouped
per sub-tab with a page picker; the window keeps `mcaElementsData` (exists) and a new `mcaAlternativesData`, and runs
the alternatives as a worker-process job (`procjob.fit_alternatives_job`).

**Tech Stack:** PyQt5, matplotlib (the Fit check's canvases), numpy; pytest with the `window`/`recorder` fixtures.

**Spec:** `docs/superpowers/specs/2026-12-10-mca-meta-tabs-design.md`

## Global Constraints

- No fit is computed in the GUI or in `lss_core/mcameta.py`; the only new fit call is `fitcore.shapes.fit_candidates_series`, in the worker job.
- No edit under `lss_core/fitcore/` (`tests/test_fitcore_pin.py` fails on one). `lss_core.fitcore.shapes` may lack `fit_candidates_series` until gidder's sync: everything must work, disabled and saying so, without it.
- No Qt or `views` imports in `lss_core/`.
- Never open, list or read anything under `sample_data/` (except `sample_data/NX_school`), `Y:\`, a network drive, or a folder named `private`. Tests use `tests/synthetic/mca_elements.py` written under `tmp_path`.
- Never write a local file path (anything like `C:\Users\...`) or a user/account name into any committed file, docstring, comment, test, MANUAL_NOTES entry or commit message; the repository is public. Refer to the interpreter as `git config lss.python`.
- Never put a chemical element's name or a line energy beside a real run in any committed text. Detector "element 1–7" is fine.
- Stage files by name; never `git add -A`. Never stash, reset, switch branches, push or force-push. Commit only.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tooltips carry the why (AGENTS.md rule 9); labels stay short. Every GUI test asserts `recorder.exceptions == []`.
- Run only the tests of what you changed, `QT_QPA_PLATFORM=offscreen "$(git config lss.python)" -m pytest <files> -n 4 -q`, and the GUI ones also with `QT_QPA_PLATFORM=windows LSS_TEST_SCREEN=portrait`. Known environment failures on this PC (not yours): test_ngui window width; under windows mode test_gui_preferences three-columns and test_gui_mca_line_markers::test_lines_marked_for_an_element.
- Colours: one per element from `lss_core.plotstyle.ELEMENT_COLOURS` (element e → `ELEMENT_COLOURS[e-1]`); the sum black; one per shape from `lss_core.plotstyle` (add `SHAPE_COLOURS`, five colours distinct from black, if none fits).

---

### Task 1: the kept numbers and the Element checks series (core)

**Files:**
- Modify: `lss_core/mcaelements_store.py` (`ElementsData`, `build`, `long_rows`, `COLUMNS`, `from_long`)
- Create: `lss_core/mcameta.py`
- Test: `tests/test_mcameta.py` (new), `tests/test_mcaelements_store.py` or the existing store tests (find them with `grep -ln mcaelements_store tests/`)

**Interfaces:**
- Produces: `ElementsData.each[e]` gains `'centre'`, `'fwhm'`, `'chi2_dof'` ((P,) float, keV for centre/FWHM, NaN where absent), from `fit.each[e]['centre'|'fwhm'|'chi2_dof']` (they exist in `mcaelements_fit.ElementsFit.each`). `ElementsData` gains `total_centre`, `total_fwhm`, `total_chi2` ((P,) float, NaN default) from `fit.total_results` (`r.peaks[0].centre`, `.fwhm`, `r.chi2_dof`; NaN where None or no peaks).
- The long form gains three columns after the existing ones, `centre`, `fwhm`, `chi2_dof` (the combined row, element 0, carries the sum's free fit's three). `from_long` reads old 7-column data with these NaN.
- `lss_core.mcameta.element_checks(d, rows=None) -> dict` with keys:
  - `'x'`: dict(frame=d.frame, q=d.q, energy=d.energy);
  - `'offset_ev'`: {e: (P,)}, `d.each[e]['centre_offset'] * 1000`;
  - `'fwhm_ev'`: {e: (P,)}; `'chi2'`: {e: (P,)};
  - `'sum_fwhm_ev'`, `'sum_chi2'`: (P,);
  - `'marked'`: {e: (P,) bool}, true where the point's words contain 'at its bound' or 'pulled' (match by `startswith`, the words are fitbench's, e.g. `'at its bound: fwhm'`);
  - `'words'`: {e: list of lists};
  - `'loss_elements'`: `(combined_I - total_I) / total_dI`;
  - `'loss_sum'`: `(total_I - I) / dI` with I, dI columns 3, 4 of `rows` (Fit lines' `mcaIntData`), NaN array when `rows` is None or its length differs from P;
  - `'summing_cost'`: (P,) from any element's `summing_cost` (the same array for all);
  - `'missing'`: True when the three kept fields are all NaN (an old saved result): the pages then say Fit lines again.
  - Division by zero or NaN errors give NaN, never a warning that escapes (use `np.errstate`).

- [ ] Write tests first: build an `ElementsData` from a real `mcaelements_fit.fit_elements` run on `tests/synthetic/mca_elements.py` data (see `tests/test_mcaelements_fit.py` for how its fixture makes the series and fits), check the new fields are finite where elements are present and match the FitResults; long form round trip keeps them; old 7-column arrays read with NaN; `element_checks` values against hand computation; marked from a words list; `loss_sum` NaN when `rows` is None.
- [ ] Implement; run the store, mcameta and `tests/test_gui_mca_elements.py` tests (saving uses the long form).
- [ ] Commit: "MCA meta tabs, task 1: the kept centre, FWHM, chi2 and the Element checks series (#570)".

### Task 2: the Element checks sub-tab

**Files:**
- Create: `views/mcameta.py` (pages), Modify: `mcacheck.py` only if a shared helper must move (prefer importing `mcacheck` helpers), `mainwindow.py`
- Test: `tests/test_gui_mca_meta.py` (new)
- Docs: `docs/MANUAL_NOTES.md` (one line for the sub-tab)

**Interfaces:**
- Consumes: `mcameta.element_checks(d, rows)`; the window's `mcaElementsPaired()` (the kept result when it pairs with the rows on show, else None), `mcaElementsViewOn()`, `mcaElementsStale()`, `mcaElementsStaleTip(why)`, `mcacheck.AGAIN`, `mcacheck.Layout`, `mcacheck._empty`; `MainWindow.makeMcaCheckPage(tabs, layout)` and its entry dict; `mcaCheckShown()`, `mcaCheckRefresh()`; the Elements page's show/hide code (`mcaElementsPage`, search `mcaElementsPage=` in `mainwindow.py`) as the model.
- Produces: in `views/mcameta.py`, `ELEMENT_CHECKS = [VS_SUM, SUM_LOSS]`, two `mcacheck.Layout`s (`'Elements against the sum'`, `'Does the sum lose anything?'`), each `build(fig)`/`draw(axes, st, part=None)` drawing from `st['meta']` (the `element_checks` dict, or None) and `st['xkey']` ('frame'|'q'|'energy' from `mcaXAxisComboBox`), `st['xlabel']`, `st['method']`, `st['why']` (a stale reason, '' when current).
- A sub-tab "Element checks" holds a QComboBox page picker (objectName `mcaMetaPagePicker0`) choosing which Layout draws on the sub-tab's canvas: on change, clear the figure, `layout.build`, mark dirty, refresh. Extend `makeMcaCheckPage` with an optional `pages=` list (the Layouts) rather than copying it; the entry keeps `pages` and the current index; `mcaCheckRefresh` draws `entry['layout']`, which the picker swaps. The existing pages must not change (their tests: `tests/test_gui_mca_fit_check.py`, `tests/test_gui_mca_element_views.py`).
- The sub-tab is added after every existing page (the Elements page's comment explains why: `mcaCheckShown` reads the page from the tab's position) and is visible exactly when the Elements page is (`mcaElementsViewOn()`).
- The state: `mcaCheckState` (or a small `mcaMetaState()` it calls for these pages) adds `meta`, `xkey`, `method`, `why`. With no paired result the page says, centred, `mcacheck.AGAIN` when a result is kept for other spectra, else "Fit lines with the per-element fits on makes these"; with `meta['missing']` it says "this saved result has no centres or widths: " + AGAIN.
- Page 1: three stacked axes sharing x: offset (eV, a zero line), FWHM (eV, the sum black), chi2/dof (log y, the sum black, a line at 1). One trace per element, markers and thin lines, legend "element e"; marked points drawn open (`mfc='none'`), others filled. The figure title (small) names the method.
- Page 2: one axes: the two loss traces with ±1 and ±2 grey bands, a zero line; the summing cost on a right axis (`twinx`), its label "summing cost (reduced chi2 excess, sum − elements)". Legend names each trace in words: "7 added − the sum's free fit, in its error", "the sum's free fit − Fit lines' sum, in Fit lines' error".
- Tooltips: the sub-tab's tooltip says what the pages are and how to read them (an element whose centre wanders: gain or offset; widths rising with rate: pile-up; loss traces beyond ±2: the sum loses or gains area against the elements, or the free fit against Fit lines). The picker's tooltip lists the pages.
- Clicking does nothing new (no click handler needed).

- [ ] Tests first (`tests/test_gui_mca_meta.py`, use `tests/test_gui_mca_elements.py`'s `_open`, `_fit`, `me7` helpers by import, as `tests/test_gui_mca_element_views.py` does): with the preference on and a 7-element file the sub-tab is visible, hidden with the preference off and on a single-element file (see how the element-views tests check the Elements page); after Fit lines both pages draw (switch the picker), the lines' data equal `element_checks` values (read back `ax.lines` y data), marked points open; a stale selection shows AGAIN; the existing sub-tab order and names are unchanged.
- [ ] Implement; run the new tests plus `tests/test_gui_mca_fit_check.py tests/test_gui_mca_element_views.py tests/test_gui_mca_elements.py`, offscreen and windows/portrait.
- [ ] MANUAL_NOTES line; commit: "MCA meta tabs, task 2: the Element checks sub-tab (#570)".

### Task 3: the alternative fits' job and series (core)

**Files:**
- Modify: `lss_core/mcameta.py`, `lss_core/procjob.py`
- Test: `tests/test_mcameta.py`

**Interfaces (gidder's, fixed until his PR):**
```python
fitcore.shapes.fit_candidates_series(x, ys, *, window, rates_mcps=None,
        kinds=('gauss', 'tail', 'voigttail', 'mixtail', 'tails2'), progress=None, stop=None) -> CandidateSeries
#   x: the full energy axis (keV); ys: the full raw spectra, one per point (list or 2-D);
#   progress(i, n) after each point; stop() -> True stops early and keeps the points finished.
#   CandidateSeries.sum[kind] -> ShapeFit; .points[i][kind] -> ShapeFit or None if stopped before point i;
#   .kinds, .names (display names, same order), .seconds
# ShapeFit: model (array on x), pearson (array), chi2, dof, r1, runs_z, even, odd, pairs, area, area_err (nan when it
#   cannot be stated), centre, fwhm, params (dict), at_bound (list of names), words (list of str)
```
- Produces:
  - `mcameta.alternatives_available() -> bool`: `lss_core.fitcore.shapes` imports and has `fit_candidates_series` (catch ImportError).
  - `mcameta.WAITS = "waits for fitbench's fit_candidates_series (xrf-fitbench, gidder's sync)"`.
  - `procjob.fit_alternatives_job(progress, x, ys, window, rates)`: calls `fit_candidates_series(x, ys, window=window, rates_mcps=rates, progress=..., stop=...)`; `progress` is the job's progress object (see `lss_core/progress.py`: `ensure(progress)`, `.start(n, text)`, `.step()` or `.stage`, `.check()` raising `Cancelled`; read how `fit_line_series` steps it); `stop` returns True once the job is cancelled (catch `Cancelled` from `check()` and return True, then let the job return the partial result: stopping keeps the points finished). It returns the `CandidateSeries` (it must pickle: it crosses the process boundary; the test's fake must too, so make the fake from module-level dataclasses).
  - `mcameta.AlternativesData` (dataclass): `kinds`, `names`, `frame` (P,), `x` (dict like element_checks' 'x'), `points` (list of dict kind -> ShapeFit or None), `sum` (dict), `fitlines_I` (P,), `rates` (P,) or None, `seconds`, `key` (set by the window), `partial` (bool: some points None). `build_alternatives(cs, frame, x, fitlines_I, rates, norm, step)`.
  - `AlternativesData` also keeps `norm` (P,): each point's factor from raw counts to the normalised spectrum Fit lines fitted (the window passes it: the median over the window's channels with counts > 0 of the fitted series' y over the raw summed counts; 1.0 when Fit lines fitted raw counts), and `step`, the channel width of `x` (median diff, keV).
  - Series helpers on it, each (P,) float NaN where None: `area_pct(kind)` = `100 * (area / step * norm) / fitlines_I - 100` (the shape's area on raw counts, over the channel width, in Fit lines' normalised units, against Fit lines' I; documented in the docstring); `area_median_pct(kind)` = 100·(a/median(a) − 1) of the shape's own areas; `chi2_dof(kind)`; `r1(kind)`; `tail_share(kind)`, `tail_length_kev(kind)` from `params` keys `'tail_share'`/`'tail_length'` when present (NaN otherwise; record in the docstring that these key names are to be confirmed with gidder's PR); `top_counts(i)` = max of the point's `model`; `err_pct(kind)` = 100·area_err/area; `missing_err(kind)` count of NaN area_err where area is finite; `at_bound_share(kind)` = share of finite points with a non-empty `at_bound`.

- [ ] Tests first with a module-level fake `CandidateSeries`/`ShapeFit` (dataclasses in the test module, named a test fake in its docstring) and `monkeypatch.setattr(lss_core.fitcore.shapes, 'fit_candidates_series', fake, raising=False)` (if `lss_core.fitcore.shapes` does not import, skip that part and test `alternatives_available()` is False via monkeypatching the import). Check availability on and off; the job with a progress object, stopping after 2 points keeps 2; each series helper against hand values; the docstrings say no stand-in numbers are made.
- [ ] Implement; run `tests/test_mcameta.py tests/test_procjob.py`.
- [ ] Commit: "MCA meta tabs, task 3: the alternative fits' job and series (#570)".

### Task 4: the Alternative fits sub-tab

**Files:**
- Modify: `views/mcameta.py`, `mainwindow.py`; Test: `tests/test_gui_mca_meta.py`; Docs: `docs/MANUAL_NOTES.md`

**Interfaces:**
- Consumes: Task 2's page picker, Task 3's `mcameta` and `procjob.fit_alternatives_job`; `runInBackground(label, fn, *args, process=True)` (returns `statusprogress.BUSY` when that label runs; raises `progressmod.Cancelled` when cancelled, or returns the partial result if the job returns one; read `mcaFitElementsAfterSum` in `mainwindow.py` as the model of a second job with Stop), `mcaElementsPlan(nums)` (per spectrum (ElementSpectra, point) and the elements), `mcaChannels()`, `ElementSpectra.sum(elements)` (raw counts summed), `ElementSpectra.rate()` ((P,E) cps), `mcaSumScript` (Fit lines' window: `(scans, lo_keV, hi_keV, all)`), `mcaIntData`, `mcaElementsKeyOf(nums)`, `mcaFitsCurrent()`.
- Produces: `ALTERNATIVES = [ONE_POINT, ALONG_SCAN, VS_RATE, VS_COUNTS, HEALTH]` Layouts drawing from `st['alt']` (AlternativesData or None), `st['alt_why']`, `st['picked']`; the sub-tab "Alternative fits" with the picker (`mcaMetaPagePicker1`), the spin box (for One point) and a QPushButton "Fit alternatives" (objectName `mcaFitAlternativesPushButton`) in its control row; `MainWindow.mcaFitAlternatives()`; `mcaAlternativesData` (None on a new file, a new Fit lines, or the preference off).
- The button: disabled, tooltip `mcameta.WAITS`, when `not mcameta.alternatives_available()`; the pages then say WAITS and draw no numbers. Enabled after a Fit lines whose spectra are current. Pressed: builds `x` (keV) of the first spectrum's sum calibration (as `mcaElementsSeries` does for an element, but for the summed raw counts: reuse the series' energies of the sum the window fitted, i.e. `self.mcaKeV(n)[:,0]`), `ys` = the raw summed counts of the chosen elements per point (`es.sum(chosen)[p]`), `window` = (lo, hi) from `mcaSumScript`, `rates` = summed `es.rate()[p, chosen]` / 1e6 (NaN-safe; None where unknown); `norm` per point as Task 3 says, from the fitted series (`self.mcaKeV(n)`) and `ys` over the window; runs `fit_alternatives_job` under label 'Fit alternatives' with `process=True`; while running the button reads "Stop" and pressing it cancels the task (as `mcaFitAction` cancels 'Fit lines'). The result is keyed with `mcaElementsKeyOf(nums)` and dropped (with a message) if `mcaIntData` changed meanwhile; drawn only while the key matches (`mcaElementsStale` gives the reason); a message names how many points were fitted and the seconds.
- Pages: One point (spectrum log y over the window with each shape's `model`, then one residual axes per shape with ±1 band, its title the five numbers of the spec, each with its noise band); Along the scan (three axes: area vs Fit lines %, vs its own median %, chi2/dof log); Shape vs rate (tail share and tail length vs summed rate, the shapes that have them; "no tail parameters" text otherwise); Misfit vs counts (chi2/dof and r1 vs top counts, log x, noise bands 1 ± √(2/dof) and 0 ± 1/√n using the median dof and n); Fit health (bar or point plots per shape: median stated error %, missing count, at-bound share). One colour per shape. Every page's small title names fitbench's method and, if partial, "stopped after k of P points".

- [ ] Tests first: with the fake patched in (`raising=False`), the button is enabled after Fit lines, runs the job (use `_fit`-style wrapping of `runInBackground` to see `fit_alternatives_job` was called with P spectra, the window and rates), the pages draw from the result (switch the picker through all five), Stop keeps the sum and the element results (cancel via raising `Cancelled` in the wrapper), a stale selection says AGAIN; without the fake (`monkeypatch.delattr(..., raising=False)`) the button is disabled with the WAITS tooltip and the pages say WAITS.
- [ ] Implement; run the meta, fit-check, element-views and elements GUI tests, offscreen and windows/portrait.
- [ ] MANUAL_NOTES line; commit: "MCA meta tabs, task 4: the Alternative fits sub-tab (#570)".

### Task 5: docs and the real-data check

**Files:** `docs/OUTPUT_DECISIONS.md` (a row: the three new 'fluorescence elements' columns, before none, after the element's and the sum's free centre, FWHM, chi2/dof; old rows read as NaN), `docs/notes/2026-12-10-mca-meta-tabs.md` (what the pages are, the owner's words and answers, how each number is made, the fitbench interface), `tests/test_private_mca_elements.py` (one more private test: with the owner's seven-element scans, Fit lines, then both Element checks pages draw with no exception and `element_checks` is finite at the points where the elements are; the controller runs it), and the spec's acceptance read-through.

- [ ] Write; the controller runs `pytest -m private tests/test_private_mca_elements.py`.
- [ ] Commit: "MCA meta tabs, task 5: docs and the real-data check (#570)".
