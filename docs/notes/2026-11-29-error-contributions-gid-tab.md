# Error contributions: what the GID tab needs, and the Reflectivity tab checked on real runs (#241, #213)

- **Date, who:** 2026-11-29, Reflection guy (data session on the owner's PC), for GUI manager and main man (#241).
- **How it is known:** reading the code (each formula below, with its line) and runs on public NX data and four
  released real series (stated per number). Nothing here changes a reduced number.

## 1. Which tab next: GID

- **GID next**, as #213 ordered.
  - **XFNTR/MCA** has the cleanest budget already: counting τ²N/M² plus the monitor term, per channel
    (`fluorescence.py:41-74`). But its fit and XeRay errors are still being compared (#144).
  - **Burns** report empirical errors. A trend's σ is rescaled to the scatter about the most general model
    (`trends.py:489-499`), so it has no budget to split.
- **GID's error bar has fewer terms than reflectivity's.** That is itself what the tab should show.

## 2. The GID contributions, one row each

The reader's default is the pinhole patch (`GIDParams.pinhole=True`, `gid.py:70`): `Experiment.gid` →
`gid.pinhole_patch` → `pinhole.level_map` per Qz level → `pinhole.join_levels`. The result is `GIDResult.data`
and `.err`, a map in (2θ, β); `products()` and `cut()` derive from it.

| Contribution | In the error bar? | Formula as coded | Set in the reader | Measured by |
|---|---|---|---|---|
| **Counting**, per (2θ, β) bin | yes | σ = √ΣN / ΣW × the mean monitor (`pinhole.py:200-214`, `:1645`); N raw counts clipped at 0, masked pixels 0 | GID worksheet: rows, bins | C10 (pinhole vs legacy on NX 11: peak error 1.0 % vs 2.5 %) |
| **Level-join factors** (between Qz levels) | yes | σ² = σ_c² + (I·frac)², frac = Σ_k (W_k/ΣW)·(δf_k/f_k) (`pinhole.py:1635-1636`); the reference level 0 | GID worksheet: join estimator 'ml', apply joins | C40/P46 (ML unbiased; NX join 1.088 ± 0.014); `gid_method_survey` (levels as collected 3 % apart, 16–84 % 0.94–1.25) |
| **Scan-join factors** (along 2θ within a level) | **no**: fitted and applied, error only logged | f, δf by `ratio_ml` (`pinhole.py:1355-1372`) | GID worksheet: join estimator | `gid_method_survey` (16–84 % 0.84–1.18) |
| **Monitor** | **no** (pinhole path) | W = M·A·P·R carries no monitor error | — | `docs/reports/monitor_noise.md` (0.04 %: negligible against the counting) |
| **Absorber** | **not applied** in the pinhole path | `PinholeFrame` has no absorber (`pinhole.py:1132`); the level factor takes up a level's absorber. The docstrings of `gid.py:49`, `:607` and `pinhole.py:1513` say "monitor and absorber": out of date | — | P28 (nominal vs calibrated foils 7–13 % per step) |
| **Footprint, polarisation, column response** | no (exact corrections) | W includes A(2θ), P = 1 − (sin 2θ cos β)², R ('fit', 'beam', 'physical') (`pinhole.py:1110-1128`) | GID worksheet: area, polarisation, response | the split test, `fit` within 1 % in 34 of 38 (+0.6 % bias); `gid_unscaled_seams` (response shifts the seam ratio by a median 7 %) |
| **S4 distance** | **no**: a shift and blur of 2θ, like Qoff | header 271 mm vs calibrated median 267.2 mm | GID worksheet: distance | `gid_method_survey`; P43 (+14 % peak width on one set) |
| **Unscaled seam** (`unmatched='unscaled'`) | **no**: factor 1, no error | `pinhole.py:1626` | GID worksheet: unmatched | `gid_unscaled_seams` |
| **Stray light, beam path** | **no**: not subtracted | — | — | `gid_stray_light` (P40: 10–14 % of an off-specular frame near the horizon, a bound) |
| **Background** | **no** (scripts); the window can subtract frames, the error not propagated | — | GID worksheet: background frames | **not measured** |
| **Within-scan excess** | **no** (no × 1.12 for GID) | `counting_scale` is used only by the reflectivity box (`TwoDDetector.py:254`) | — | **not measured for GID**; the burn pulls (SD 1.00–1.25, stretched estimator) hint at one |
| **Repeat drift** (a level measured twice) | **no** | — | — | `gid_method_survey`: 4.7 % between repeats |

The legacy patch (`pinhole=False`) has its own budget:
- counting N/M² per pixel;
- the monitor's 0.04 % per frame (`TwoDDetector.py:114`, `:197-199`);
- the h/v join factors' error, propagated per point (`gid.py:269`, `:345`);
- overlaps averaged as (σ₁ ⊕ σ₂)/2.

The tab can stay with the default and mention the legacy patch in a tooltip.

## 3. The arithmetic for main man's split (`error_budget.gid`)

- **On the map (2θ, β), the default.** Per bin there are two parts, and they add in quadrature exactly:
  - counting = √ΣN/ΣW × m̄;
  - level joins = I·frac.

  `join_levels` already has ΣN and ΣW (`info['join']['sum_counts']`, `['sum_weights']`, transposed against
  `data`). **Checked on NX 11+12:** √ΣN/ΣW × m̄ matches `err` to 0.13 % where frac = 0.
- **Products: split after the regrid, or regrid the variances.**
  - `products()` interpolates σ linearly with `griddata` (`gid.py:567`), so a split of the angle map does not
    survive the Q regrid in quadrature.
  - Either regrid each part's variance, or split `products('Angles')`.
- **Integrals and cuts understate the level term.** `h`, `v`, `vc` and `cut` add σ in quadrature over cells
  (`gid.py:585-593`). But a level's factor error is common to every cell of that level, so it should add
  linearly.
  - **On NX 11+12** (one join, 1.088 ± 0.014), integrated over β at each 2θ:
    - counting 2.3 % of I (median);
    - level term 0.04 % as reported, against **0.7 % if added linearly**: 8 % of the variance (p90 11 %);
    - the total error is 4 % too small (max 6 %).
  - Integrated over 2θ at each β it matters less: 0.3 % of the variance, total up to 1.7 % too small.
  - A split should show the correlated version and say the product's own σ lacks it.
- **Across levels, frac adds linearly** (`pinhole.py:1635`). Independent level factors would add in quadrature
  per bin. The difference matters only where two or more joined levels share a bin, and it errs on the large
  side.
- **For main man's issue list** (none are fixed here):
  - the level term in integrals and cuts (understated);
  - the scan-join factor errors (not propagated);
  - the stale "absorber" docstrings;
  - frac added linearly across levels.

## 4. Examples for the GID tab's figures

- **Figure 1, the error by contribution:** NX school scans **11 + 12**, the pinhole patch with two levels and one
  join (public). Show the h integral (against Qxy) with counting, level joins as reported, and level joins
  correlated.
- **Figure 2, where the counting comes from:**
  - **Preferred:** `tests/synthetic/gid_levels.py`, three levels with known efficiencies (1, 0.8, 1.25), so a
    figure can show each level's factor against its truth.
  - **Alternative:** one NX frame of scan 11, which is public.
- **Real data:**
  - **GID detector images stay restricted, before 2019 too.** No private GID frame or map may be shown.
  - **The four burns released in the burn-shoulder study** (#199; `docs/notes/2026-11-27-four-private-burns-published.md`)
    are the only private GID results that may be shown, and only as that study shows them: per-frame curves
    and fits, never a frame.
  - **Summary numbers may be quoted**, for example `gid_method_survey`'s join spreads.

## 5. Numbers the GID tab must reproduce (NX 11+12, defaults)

| Quantity | Value | Tolerance |
|---|---|---|
| level join factor | 1.0878 ± 0.0136 (χ²/dof 0.89) | 1e-4 |
| counting/err where frac = 0 | 1 | 0.2 % |
| per bin: median σ/I | 0.577 | 1 % |
| per bin: median level share of the variance | 2e-5 (p90 5e-4) | factor 2 |
| β-integrated, median counting/I | 2.3 % | 0.1 % |
| β-integrated, level term/I: reported (quadrature) / correlated (linear) | 0.04 % / 0.7 % | 0.05 % |

Made with `Experiment('sample_data/NX_school/2026sep/20260923').gid([11, 12])`.

## 6. The Reflectivity tab, checked against the studies

**On real runs:** `docs/studies/error_contributions_real/` (figure G1, `breakdown_A.csv`, `shares.csv`) runs
`error_budget.reflectivity` on four released series from before 2019 (A–D, the C63 series).
- **The parts add exactly:** relative closure ≤ 3e-16 to `sigma_meas` and to `sigma_total`, defaults and
  `between_scans` on.
- **They agree with main man's NX note:**
  - the excess is 20 % of the counting variance on every series;
  - the monitor is 0.04 % of R;
  - the background matters only at high Qz.
- **Real runs lean more on the patch than NX.** Above Qz 0.1 the factors carry 23–89 % of the variance (median
  56 %).
- **The file's column is 1.0–1.9 × the measurement error.**
- **With `between_scans=True`, the step error is the largest part above Qz 0.25 (36–62 %).** σ/R there goes from
  1.0 % to 3.2 % (series A). The tab could show series A as a second, real example: `breakdown_A.csv` is the
  small CSV that draws it.

**Rows to update in `errorwindow.py` ROWS:**
- **"Misses between scans"** quotes the 17b number ("17 % of real foil joins beyond 3σ at Qz 0.05–0.25") as
  open. It is no longer open.
  - **`reflectivity(between_scans=True)`** (#218, off by default) adds the measured step error X per join:
    0 below Qz 0.05; 0.8 % at 0.05–0.25 for joins ≥ 1 min apart; 5.6 % above 0.25 (`BETWEEN_SCANS_17C`).
    `error_budget` already splits it as `between_scans` (in PARTS and COLOURS, but no ROWS entry).
  - **Suggested row:** "Between scans (step error, 17c) | an option (off by default) | X: 0 / 0.8 % (≥ 1 min) /
    5.6 % by the later scan's first Qz, into the factors' covariance | `Experiment.reflectivity(between_scans=)`,
    scripting only | `docs/studies/excess_remedy_real/joins`, `causes`, `slopes`, `slits`".
  - **Why misses happen there:**
    - steady same-absorber joins miss 38 % above Qz 0.25;
    - mid-Qz misses come with a slope change across the join (sample dynamics);
    - high-Qz misses grow with photon dose (damage);
    - an S1 opening above 0.25 steps −18 %.
- **"Absorbers"** could give the foils' certainty in its tooltip: a step is known to ±0.6 % (68 %) below Qz 0.25
  and ±3 % above (`docs/studies/excess_remedy_real/joins`, C0b).
- **A report-only row** could name the join checks (`Experiment.join_checks`, `p29_check`, C75): the slope change
  across each join and the P29 run flag. They flag a doubtful join and change no σ.
- **Not verified here:** the window itself (I did not open it). These checks are on `lss_core.error_budget`,
  which the window calls.
