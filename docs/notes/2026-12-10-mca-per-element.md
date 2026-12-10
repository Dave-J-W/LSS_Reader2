# The MCA tab fits the seven elements and their sum (#570): what the owner chose, gidder's units, the stand-in

- **Date, who:** 2026-12-10, the GUI manager's session for #570 (asked by the owner, 2026-12-09: "We will be fitting
  all the 7 element MCA spectra as well as their sum. This requires some planning for data handling, plotting, and
  interfacing.")
- **The owner's answers** (the design, `docs/superpowers/specs/2026-12-10-mca-per-element-fits-design.md`):
  - 2026-12-09, by menu: **which result** "1 and 2": the sum's fit stays a result, and the seven per-element
    intensities combined are a second one; **the method** "Leave to fitbench"; **the views** all four (spectra
    overlaid, result per element, a Fit check grid, ratio to the sum), "on/off options for most of these"; **the
    element selector** on the MCA tab, saved per SPEC file, the Preferences keeping the default.
  - 2026-12-10, the open points: default view "Sum + combined only" (the elements hidden until Elements is ticked);
    Ratio "Divide element by sum"; Overlay "One picked point"; the design "Build from it".
  - 2026-12-10, the method (fitbench's module docs, `lss_core/fitcore/elements.py`): "Let's fit the sum as best as we
    can (don't hold parameters fixed, such as location), then use that as a seed to fit the elements, but also don't
    hold the elements fixed."
- **gidder's fields and units** (fitbench PR #51; `lss_core/mcaelements_fit.py`, the `OUTPUT_DECISIONS` row):
  - per element and point: centre, FWHM, height and area with their errors (as fitbench fitted them; area in x
    times y units), chi2/dof, dof (points in the window minus 5 parameters with the background 'own', 4 'scale',
    3 'held'), the background at the line's centre;
  - an element's **I** is its line's area over *its own* channel width at that point, dI likewise;
  - the **combined** I is the elements' I added; dI their statistical errors in quadrature plus the held
    background's correlated part (`bg_err`, 0 with 'own') over the elements' mean width (approximate where the
    widths differ). Not fitbench's combined area itself, which is in x times y units;
  - the **ratio's denominator** is fitbench's free fit of the sum, its area over the sum's channel width
    (`total_I`), so the elements are divided by a sum fitted the same way and their shares add to about 1;
  - **centre offset:** the element's centre minus the sum's free centre (keV); **summing cost:** gidder's reduced
    chi2 difference, `excess_total - excess_elements`: the sum's reduced chi2 minus 1, less each element's reduced
    chi2 minus 1 summed over the elements;
  - fitbench's **words** per element and point ('absent', 'at its bound: ...', 'pulled: ...', 'not converged');
  - the files' `#@DCT` **dead-time factors** weight the elements, 1.0 where an element is absent or its factor is
    not known.
- **The stand-in, and how it went:** until fitbench delivered, the reader fitted each element with Fit lines' own
  fit (`fit_line_series`, its shape from that element's series and held) and added the areas, named "stand-in" in
  every view and file, behind the preference (off), never shipped. The data (`lss_core/mcaelements.py`), the store
  (`lss_core/mcaelements_store.py`), the exports, the workbook kind and the views were built and tested on it
  (tasks 1 to 4). Fitbench's `fit_elements` (xrf-fitbench#50, vendored by #572) then replaced it behind the same
  interface (task 4b, f8cfedef): `from_fitcore` converts fitbench's result. The stand-in's tests were replaced
  deliberately, and a test checks that its name is gone from the code. The sum (`mcaIntData`, `_flu.txt`, the
  'fluorescence' rows) was Fit lines' throughout, bit for bit with the preference on and off.
- **How it is known:**
  - tests: `tests/test_mcaelements.py` (the sum is `combine_channels`' to the bit), `tests/test_mcaelements_fit.py`
    (the conversion on a hand-made result, the dead-time factors, the worker, end to end on synthetic scans with a
    known truth, the elements' channel widths equal and up to 10 % apart), `tests/test_gui_mca_elements.py` and
    `tests/test_gui_mca_element_views.py` (the window, the store, the exports, the views);
  - the synthetic run (`tests/synthetic/elements_scan.py`, 12 points, seed 3): the combined I within 0.085 of its
    error of Fit lines' sum and 0.036 of the free sum; shares adding to 1.0000 to 1.0003 (`docs/COMPARISONS.md`
    C136);
  - real data: gidder's private study s41 measured fitbench's method on two real energy scans
    (`tests/test_real_fit_elements.py`, C135). The reader's own private test, `tests/test_private_mca_elements.py`
    (the sum to the bit, the dead-time factors, the combined within 1 % of the free sum on three points and in the
    window), has run: private: 7 passed on e18546a4 (tests/test_private_mca_elements.py, the owner's real seven-element scans). It skips cleanly without the data. The preference stays off by
    default: whether it goes on is the owner's call (rule 16).
- **Numbers that changed:** only the per-element results, behind the preference; the sum is unchanged. The
  `docs/OUTPUT_DECISIONS.md` row of 2026-12-10 ("fitbench's method replaces the stand-in").
