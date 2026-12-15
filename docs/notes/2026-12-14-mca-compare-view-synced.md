# The Compare presets view on the real compare, after gidder's sync

- **Date, who:** 2026-12-14, gui man (task 7 of the compare view of #636 §4, the spec of the MCA fit options as
  presets; gidder's sync, PR #664, which brought fitbench's `lss_core.fitcore.compare` into the reader, is merged)
- **Answer:** the view runs on the real `fitcore.presets.compare` (a wrapper of `fitcore.compare.compare`). Where its
  interface differed from the copy the view was built against (`tests/fake_compare.py`), the view was changed, and the
  test double was made to match it (it now uses the real `Row`, `Pair` and `scatter.ScatterShape`):
  - **The per-point words and bounds** live with each fit's statistics (`points[name]['total']['words']` and
    `['at_bound']`, and the same per element), not beside them. `mcacompare.point_lists` reads them there (the sum's
    fit's by default, an element's by index), as `stat` reads the numbers.
  - **`Pair.extra`, `F` and `p` are per point** (arrays, the elements added), not one number. D4's line
    (`mcacompare.lr_line`) is now per point and is compare's own test: the drop in χ² at which its quasi-likelihood F
    test crosses 95 %, F⁻¹(0.95; k, dof_b) · k · X2_b / dof_b, with X2_b and dof_b the larger model's, the elements
    added. The old line, the plain χ² quantile, ignored the scatter beyond Poisson (real χ²/dof 1.2 to 4) that compare
    allows for, and would have called nearly every term warranted. D4's trace is the deviance's ΔD (each preset's
    per-element deviances from compare's points, added; gidder's answer on D4: plot what the F test uses), so a point
    lies beyond the line exactly where compare's p is below 0.05 (tests/test_mcacompare_real.py checks it on the
    plotted page, on both sides). compare's own `delta` is the Pearson χ²; the view keeps only its Δ fitted
    parameters and its NaN for presets fitted to other channels.
  - **`delta` adds the elements** (and is NaN where the two presets were fitted to other channels); the double's did
    the sum alone. Its Δ fitted parameters on the double's two elements is now 2, not 1.
  - **`LINE_P`** is in the module `fitcore.compare`, not on the `presets.compare` function. `mcacompare.compare_line_p`
    reads either (0.05 both ways), and `build` uses it when it is given no `line_p`.
  - **`scatter.ScatterShape` has no `x`, `data` or `model`.** Its fields are e0, params, errors, dev, dof, lines, ok
    and words. compare does not keep the source sum the shape was fitted on, so D7 cannot draw it. D7 now says
    `NO_SOURCE` and gives, in words, where compare sized the shape (`scatter_source`'s words, with "fitted once, by …"
    where it was shared), the shape fit's deviance per dof and the shape's own words (`mcacompare.source`'s `dev_dof`
    and `shape_words`). Drawing the sum would need fitbench to keep it in its result: a request for gidder, not made
    here.
  - **A failed or stopped row** has `elements == []` (the double gave NaN dicts), and `unranked` holds only the
    fitted presets compared on other channels (the double listed the failed ones). `Comparison.row` raises KeyError
    for an unknown name, and `results` is a plain dict. The view reads none of these differently.
  - Unchanged: `Row`'s fields and the stats' names (`chi2`, `deviance`, `dof`, `n_params`, `r1`, `runs_z`, `area`,
    `centre`, `fwhm`, `tail`, `tail_kev`, `step`, `bg_at_centre`, `elastic`, `compton`, `shift_kev`, `fitdev`), `curves`'
    keys, `recommended`, `reason`, `qaic`, `stopped`, `words` and `scatter_source`'s keys.
- **Rate laws:** fitbench #60, the change that ships the seven-element detector's two count-rate laws, came with the
  sync, and built-in "Tail, scatter held with the rate blur" names the one fitted below the edge. No input count rates
  reach the per-element fit from the window or the layout yet (`mcapresets.WAITS`), so compare is given none either
  and no preset uses a law in the reader. D6's canvas words, D6's tooltip and the tab's tooltip say so now, not "no
  rate law ships".
- **A preset compared gives Fit lines' numbers.** `tests/test_mcacompare_real.py` fits two built-ins with the real
  compare on synthetic spectra, then Fit lines' per-element fit with the first in force: every element's I and dI
  agree within 1e-9 relative. The first run disagreed by 0.017 %. The test had set the preset only for the
  per-element fits and left the Fit options as they were, whereas the window puts the preset's sum section into its
  Fit options whenever a preset is chosen (`mcapresets.to_legacy`), and compare puts each preset's sum section into
  the line options itself. With the test modelling the window, the two agree; neither `mcacompare.inputs` nor compare
  was changed.
- **The real data:** `tests/test_private_mca_compare.py` (private, rule 16) runs the window's Compare with the
  default picks on the owner's first listed seven-element scan and checks that the preset in use gives Fit lines' own
  combined areas where the line stands (within 1e-9). Fit lines' rows there carry the pile-up correction (#421, on by
  default for the seven-element Xspress3X) and compare's numbers do not, so the test converts the preset's fit with
  the window's correction, as Element checks' selector does. It is run on the owner's PC; its result goes in the
  pull request (`private: N passed on <sha>`).
- **How it is known:** tests: `tests/test_mcacompare_real.py` (the real compare), `tests/test_mcacompare.py`,
  `tests/test_views_mcacompare.py`, `tests/test_gui_mca_compare.py` and `tests/test_expgui_fluo_compare.py` (the
  double, now faithful); reading of `lss_core/fitcore/compare.py` and `scatter.py` for the interface.
- **Numbers that changed:** none of the reader's outputs. On D4 the line moved from the plain χ² quantile to compare's
  F test, and the trace from Δχ² (Pearson) to Δ deviance (display only).
