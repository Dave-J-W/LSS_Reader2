# The escape gate (#364) on the six new-energy blanks: it stays off, and should

- **Date, who:** 2026-12-03, main man (covering gidder, by the owner's word), for #396.
- **Question:** does `fit_line_series`' escape gate ('auto': fit the Si escape on the sum only where it matters)
  behave on the six released blanks of `tests/reference/mca_scatter_new_energies/` (7.24, 18.3, 20, 20.25 keV),
  which `tests/tools/xrf_blanks.py` could not read (its line targets were keyed by 10, 9.2 and 6.1 keV only)?
- **Tool change:** `xrf_blanks.targets_of` reads a folder's `blanks.csv` `targets` column (else the old table);
  `design`, `measured`, `BlankCond` and `condition_index` take the folder, whose own `scatter_fits.csv` /
  `quantities.csv` give the detector. `xrf_escape_limits.py --folder` runs on it (default: every blank of its
  `blanks.csv`). The ten clean blanks' conditions, seeds and numbers are unchanged.
- **The run:** `python tests/tools/xrf_escape_limits.py --folder tests/reference/mca_scatter_new_energies
  --out docs/studies/xrf_escape_limits/new_energies --replicates 20` (window 50, modes strip/auto/fit, ratios
  0–3; 150 conditions × 20 series of 10 spectra; on this PC). Output committed beside the ten-blank study.
- **Findings** (measured, public blanks with synthetic lines of known photons):
  - **'auto' equals 'strip' everywhere**: the gate fitted the escape in 0 % of series at every new energy,
    18.3 keV included (Y Kβ ≈ 0.18 keV above the elastic escape). No spectrum is refused (fallback where the
    sum's line isn't credible).
  - **Always fitting the escape is worse** at 18–20 keV, so the gate's "off" is right: Y K's |pull mean| of the
    fitted series 4.85 / 3.72 / 5.54 (max 13.8 / 12.3 / 14.4) at 18.3 / 20 / 20.25 keV against 1.07 / 0.67 /
    1.22 with the strip; at ratio 3 on 18.3 keV pull mean −3.86 (fit) vs −1.31 (strip). As #396 expected, the
    escape isn't measured there and the fit sits at its bound. Br K, Rb K, Pb L: both modes alike.
  - **18.3 keV, Y K with the strip** reads low: median relative error −5.9 % at ratios ≥ 1, pull mean from
    −0.14 (ratio 0.1) to −1.31 (ratio 3): the escape's leftover under Y Kβ. Y K at 20.25 keV is similar
    (−6.2 %), at 20 keV −2.1 %. Rb K and Br K at 18.3 keV within −4 %, pull SD 1.1–1.2.
  - **7.24 keV** (Ti K, La L): with the strip |pull mean| ≤ 0.84 and median relative error within ±0.3 %;
    always fitting the escape is a little worse (La L +2.7 %, |pull mean| up to 1.21).
    Kept apart by blank as the review asked (`docs/notes/2026-12-02-last-data-prs-review-caveats.md`): with no
    line the fallback's pull mean is −0.52 on E7.24-a and +0.61 on E7.24-b (strip): each blank's own background
    under Ti K, of opposite sign. The summary's per-line rows pool them; `conditions.csv` has them per blank.
  - Limits on every series (ratio ≤ 0.3): 95 % coverage mean 0.90–0.95 per energy, min 0.69 (E7.24 Ti K).
- **How it is known:** the run above; `docs/studies/xrf_escape_limits/new_energies/summary.txt` and
  `conditions.csv`. No reader code changed, so no output decision.
- **Open:** the strip's −6 % on Y K at 18.3 and 20.25 keV is the next thing to look at for those energies
  (escape template shape near Y Kβ); not opened as a task until someone measures at those energies.
