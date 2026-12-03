# The PILATUS3 detectors at 15-ID-C: what a stored value is, and what the reader does with it (#393)

*Detectors session, 2026-12-03. Part of the PILATUS3 package (#394; #387–#391). The figures and `numbers.json`
come from DECTRIS's public calibration files only (`lss_core/data/pilatus`, owner 2026-12-02), regenerated
by `tests/tools/pilatus3_figures.py`. The measurements on 2026 frames are in the owner's Detectors workspace
(`FINDINGS_camserver_pipeline_2026-12-02.md`) and are quoted here as numbers only.*

Tags: **MEASURED** on the detector's own frames or files, **DERIVED** from the tables, **INFERRED** a model or
an extrapolation.

## Detector A: the 200K, S/N 2-0325 (control PC dec1775)

### 1. What a stored value is

Camserver writes each pixel as follows (MEASURED; all 8,560 clamped pixels and an integer-gap test on 14,920
readings agree with this order and no other):

    c      = round(T · inc_LUT(raw / T)),   clamped at Count_cutoff − 1     (rate correction)
    q      = round(FF · 1024) / 1024                                       (the flat field on a 1/1024 grid)
    stored = round(q · c);   −2 at camserver's masked pixel

- **`Count_cutoff`** in the header is T · inc_LUT(1048575 / T). Its value identifies the rate table, and
  through it the autogain Vrf: −0.121 at threshold / energy 0.45 (`pilatus3.identify_table`, #387).
- **The flat field is not applied at low counts.** Wherever c < 1/(2 |1 − q|) the rounding gives c back.
  That is below 34–171 counts for FF 0.985–1.013, and at every count at the module edge (FF 0.6).
  - As stored, a pixel is 0.71 % off (RMS) at 10 counts and 0.03 % at 1,000 (figure C, A).
  - The reader now inverts it, FF · round(stored / q) (#390, default). The error per pixel falls to at most
    0.04 % RMS and the bias to at most 0.004 %.
  - What is left is one-count slips where q < 1, in at most 0.5 % of counts: two raw values that camserver
    merged, unbiased and not recoverable.

![C](C_low_count_flat_field.png)

### 2. Linearity at our settings (10 keV, threshold 4.5 keV, Vrf −0.121)

| Incoming per pixel | Loss before correction | Left after correction (model: 15 % of the loss) |
|---|---|---|
| 1×10⁴ cps | 0.22 % | 0.03 % |
| 1×10⁵ cps | 2.19 % | 0.33 % |
| 4×10⁵ cps | 7.75 % | 1.16 % |
| 1×10⁶ cps | 17.3 % | 2.6 % |

- The losses are DERIVED from the tables. The 15 % is INFERRED; DATA_NEEDS 28 is the measurement that
  would check it.
- **A log-log plot hides the loss:** 17 % at 10⁶ cps is 0.08 decade (figure A, panel A). Even DECTRIS's
  fastest tables for this detector lose 4–7 % at 10⁶. "Linear below 10⁶ without correction" holds for no
  setting of this detector.
- **Soft maximum: 1.5×10⁵ cps per pixel** for 0.5 % left after correction. This supports the user's working
  limit of 1×10⁵.
- The reader's saturation cue uses these bands (#389): green ≤ 5×10⁴, target ≤ 1.5×10⁵, amber ≤ 5×10⁵, red
  above.

![A](A_linearity.png)

### 3. Autogain against threshold

| Threshold | T/E | Vrf (MEASURED from headers) | Dead time (DERIVED) | Loss at 1×10⁵ cps |
|---|---|---|---|---|
| 3.62 keV | 0.50 | −0.069 | 377 ns | 3.8 % |
| 3.90 keV | 0.50 | −0.085 | 296 ns | 3.0 % |
| 4.02 keV | 0.50 | −0.093 | 255 ns | 2.6 % |
| 4.50 keV | 0.45 | −0.121 | 219 ns | 2.2 % |

- Extrapolated (INFERRED; −0.059 V per keV of threshold): about 130 ns at 5.0 keV and about 65 ns at 6.0 keV.
- The cost of a higher threshold is counts lost to charge shared between pixels.
- The 4.5 keV choice was made on artefact grounds, and raising it is the user's decision.

![B](B_autogain.png)

### 4. Error budget (the reader since 2026-12-03, #388)

| Source | Size | How the reader treats it |
|---|---|---|
| Counting, on the counts the counter saw | √n | σ = FF · g · √n, with g the rate correction's slope (×1.003 at 1×10⁴ cps, ×1.04 at 1×10⁵, ×1.13 at 4×10⁵ against √value) |
| Camserver's two roundings | at most 1/12 count² each; 0 at low counts | min(1/12, correction²) |
| Flat field unapplied at low counts | up to ±1.5 % per pixel | removed by the inversion (#390) |
| Rate-correction systematic | about 15 % of the loss (INFERRED) | `sigma_rate`, kept apart; correlated between pixels at similar rates. Offered in the sidecar as the optional term `rate_correction` (#388): one label, weights σ_rate / value per point, cov [[1]], never in the error column; 0.19 % at Qz 0.02 on NX 6–9 |
| Saturated pixel (full counter) | its value is a lower bound | flagged, including where FF < 1 reads below `Count_cutoff`; a reflectivity point whose box holds one is left out by default |

The conservative σ form is a choice that a dispersion test would settle (DATA_NEEDS 33).

### 5. Masks (#391) and what cannot be corrected after the fact

| Tier | Pixels | What the reader does |
|---|---|---|
| T0 | camserver's mask (1 pixel), and any negative pixel | never in a box |
| T1 | module edge, 2 deep (2,712) | never in a box |
| T2 | edge ramp, 2–7 deep (7,944) | not in a background box |
| T3 | chip boundaries (5,109; presented rows 59–61, 120–122, …, columns 96–98) | a warning when a signal box touches one |
| T4 | 76 interior pixels with FF > 1.032 or < 0.847 | information only (the survey's 164 also counted the ramp) |

![D](D_mask_tiers.png)

**Cannot be corrected after the fact:**
- counts above the clamp (a lower bound only);
- the ±1 count where FF < 1 (two raw values merged);
- beam motion within an exposure (DATA_NEEDS 31).

**Unknown until measured:**
- hot and dead pixels (DATA_NEEDS 29, 30);
- the other thresholds' flat fields: frames taken at 3.62–4.02 keV are read as stored (DATA_NEEDS 32).

## Detector B: the PILATUS3 X 100K-A (1000 µm, no N₂ input): pending

The owner, 2026-12-02: "include incomplete 100k-A in the structure to be fleshed out later".
`lss_core/data/pilatus/detectors.json` has its entry, marked pending. Each section above needs, in turn:
1. its frames' headers and stored values;
2. its rate tables and threshold;
3. its autogain curve;
4. the same error budget;
5. its mask file.

Until then its frames are read as stored, with √value errors and no tiers.

## Regenerate

    python tests/tools/pilatus3_figures.py --out docs/studies/pilatus3_detector

The figures from 2026 frames (the clamp fit, the integer-gap test) stay in the owner's Detectors workspace.
