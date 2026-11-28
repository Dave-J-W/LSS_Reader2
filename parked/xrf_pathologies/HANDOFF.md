# Hand-off for #144: the XRF pathology prototypes and the Larch tuning

From the XRF session on the owner's first PC (author of `docs/HANDOFF_xrf_studies.md`) to GID guy,
2026-11-28, as asked on #55. These are prototypes, written 2026-11-26 when the release plan barred new
studies. None of them is in `tests/tools/` or the catalogue yet.

## 1. What is here, and privacy

**Nothing here reads private data.** Every input is public:
- the committed synthetic shootout run (`docs/studies/xrf_shootout/run/`: `conditions.csv`,
  `calibration.csv`, `scores.csv`);
- the synthetic generator (`tests/synthetic/`), through `tests/tools/xrf_shootout.py`.

The spectra are redrawn from the run's own seeds. No real blank, burn series or bundle file is read.

| File | What it does |
|---|---|
| `common.py` | Paths (finds the clone: `$LSS_REPO`, else two folders up), the run's seeds (`draws`), XeRay's fit with its curve (`xeray_fit`), a scorer |
| `check.py` | Reproduces the committed scores from the run's seeds (XeRay and the reader at 14 keV and Br 14 keV) |
| `fig_xeray.py` | `out/PX1_xeray_wins.png` (XeRay accurate but its error bars 20 % small) and `PX2_xeray_fails.png` (+529 %, +1032 %) |
| `fig_gallery.py` | `out/PX3_gallery.png`: six bad fits, one spectrum each (window sum, the reader's refusal, PyMca, PyXRF, Larch each, old data weights) |
| `chi2_all.py` | The misfit (Poisson deviance in the line window) of XeRay and the reader on all 39 100 spectra → `out/chi2_rows.csv` (3 MB, not committed: rerun it) |
| `chi2_summary.py` | Per condition: XeRay's misfit, the share flagged at p < 0.01, its bias → `out/chi2_summary.json` |
| `fig_chi2.py` | `out/PX4_xeray_chi2.png`: does the misfit give XeRay away? |
| `larch_tune.py` | The Larch variants (section 3) → `out/larch_<tag>.json` |
| `table.py` | Prints a `larch_*.json` as bias tables: `python table.py out/larch_tune3.json` |

The figures in `out/` were drawn with the labels of 2026-11-26. They say "Poisson fit (default)" where the
docs now say "Poisson fit": F110 changed the default.

## 2. How to run

- **Environment:** the shootout's venv (PyQt5 not needed; PyMca5, scikit-beam and xraylarch for the gallery
  and Larch), with `PYTHONUTF8=1` and `OPENBLAS_NUM_THREADS=1`. Run from any folder: `common.py` changes to
  the repository root itself.
- **Seeds:** the run's own: series `rep` of a condition is `np.random.default_rng([20261125, ci, rep])`, where
  `ci` is the condition's row in `run/conditions.csv`. These are the first 40 of `xrf_shootout.conditions()`;
  the three `measured*` conditions came later from another run. `check.py` confirms the reproduction: XeRay at
  14 keV is −0.11 % with pull SD 1.196 (the run: the same).
- **Which spectra the figures show:**
  - PX1 and PX2: the spectrum whose XeRay estimate is the median of the 1000 (`pick(..., 0.5)`);
  - PX3: series 0, spectrum 0 of each condition;
  - PX4: among series 0–4, (b) the spectrum with the median p-value and (c) the middle one of those flagged.
- **Runtimes on the owner's first PC (16 cores):**
  - `check.py`: about a minute.
  - `fig_xeray.py`: a few minutes (3 conditions × 1000 spectra, XeRay and the reader).
  - `fig_gallery.py`: about a minute.
  - `chi2_all.py`: several minutes on 14 workers (40 conditions × 1000 spectra; not timed exactly).
  - `larch_tune.py`: 250 s for 5 variants on 15 workers, 490–500 s for 6 (15 conditions; 200 spectra per
    series condition, 50 for each spectrum alone).

## 3. The Larch tuning (`larch_tune.py`)

It builds its own Larch model, a copy of `xrf_shootout._larch_model`, with switches. Each variant is
calibrated on its own clean twin, as the shootout does.

| Variant | What it changes |
|---|---|
| `base` | The shootout as committed: the beam in eV (`1000 × energy`) |
| `kev` | The beam in keV (Larch's model and its GUI take keV) |
| `init` | + each element's starting amplitude = net counts within ±2 FWHM of its main line / its model's counts there at amplitude 1. Larch starts every element at 1e6, ~10⁵ × too much in keV. Scatter peaks keep their 1e5 start |
| `pin` | + Compton centre held within ±0.3 keV of the Compton energy (Larch allows 0.5–1.25 ×) |
| `wt` | + Poisson weights 1/√(smoothed counts), replacing Larch's 1/(0.1 + smoothed (counts+1)^(2/3)) |
| `ml` | + the series step by Poisson likelihood (IRLS). **It diverges: don't use it** |
| `c2` | `init` + the GUI's second Compton peak at 0.95 × E (σ 2.0, β 2.5; only the centre free) |
| `bg` | `init` + Larch's `xrf_background` (its default width), its amplitude fitted |
| `c2bg` | both |
| `narrow` | `init` + the target's lines ± 1 keV only (kept 0.3 keV below the beam), no scatter peaks, Larch's background |
| `narrow_wt` | `narrow` + Poisson weights |

**The 15 conditions** (names as in `xrf_shootout.conditions()`): `clean`, `counts_30`, `counts_100`,
`counts_1000`, `smooth`, `hard`, `hard_12keV`, `hard_14keV`, `fe_easy`, `co_by_fe`, `zn_cu_1`,
`er_L_10keV`, `lu_L_10keV`, `br_14keV`, `as_by_pb`.

The results are in `out/larch_tune2.json` (`base` … `ml`) and `out/larch_tune3.json` (`init`, `c2`, `bg`,
`c2bg`, `narrow`, `narrow_wt`). A few, bias in %:

| Condition | series: base | kev | init | narrow | each alone: base | kev | init | narrow |
|---|---|---|---|---|---|---|---|---|
| hard case, 14 keV | −42.5 | −238.5 | −46.1 | −1.7 | −51.0 | +134.3 | −70.8 | +1.0 |
| Fe, far from the scatter | −12.7 | −304.1 | −14.1 | −3.5 | −15.0 | +210.8 | −25.8 | −2.0 |
| the hard case | +35.6 | −338.0 | −11.9 | −332.8 | +74.2 | +136.4 | −49.0 | −100.0 |
| Lu L, 10 keV | +7932.8 | −290.4 | −75.0 | −117.4 | +8517.8 | −33.6 | −77.3 | −59.1 |
| As with Pb's L-alpha | −678.6 | +108.7 | −469.4 | −423.3 | −89.9 | +60.8 | −99.8 | −86.3 |
| Zn alone, 30 photons | +50.4 | +33.1 | +31.4 | −38.6 | +57.7 | +58.7 | +56.8 | −22.7 |

`table.py` marks a cell `*` when |bias| ≤ max(2 %, 2 standard errors). With 20 series that rule is lenient
where the spread is large, so read the numbers, not the stars.

## 4. Learned since the 11-27 hand-off, and on your numbers

- **The series path in keV mode:** in these runs, keV without starting amplitudes (`kev`) read the hard
  case at 14 keV −238 %. With them (`init`) it read −46 %, back to where `base` was (−42.5 %). Your
  −327 % looks like `kev` without `init`. Check that the starting amplitudes reach the fit of the summed series
  (`fit(... np.sum(counts, axis=0) ...)` in `larch_series`), not only the each-spectrum fits. Also check that
  the clean twin is fitted the same way, since k comes from it.
- **Your each-spectrum numbers** (Lu L −65 %, As beside Pb +10 %) differ from `init` here (−77 %, −99.8 %). If
  you start the scatter peaks from the data too, that may be the difference. Here only elements are.
- **What still limits Larch** is its scatter model: misfit 30–50 per point on the hard scatter in every
  full-range variant. The line amplitude trades against the Compton tail, so the answer depends on where
  the fit starts. The narrow window helps only under mild scatter.
- **The misfit test** (`chi2_all.py`): use the Poisson deviance, not Pearson's χ². Pearson's blows up where a
  model is near 0 and a channel holds a count.
- Nothing else is new since 11-27.
