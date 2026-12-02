# reductus against the reader on NX scans 6–9 (#278)

- **Date, who:** 2026-12-01, Reflection guy (data session), for #278. Follows #277
  (`docs/notes/2026-11-30-reductus-joining-and-errors.md`).
- **Answer:** reductus can run on NX only through a hand-made input, and then it compares only two steps: the
  monitor normalisation and the merge of repeated Qz. Where it has the same counts and the same scale, its R is
  the reader's to rounding (|ΔR/R| ≤ 2·10⁻¹⁶). In the three overlaps the two differ by 0.1–0.7 % (median),
  1.4 % at most, which is under 1.8 σ of the reader. That comes from how each combines the two scans there,
  not from the counts. No number of the reader changes, so there is no row in `docs/COMPARISONS.md`.
- **How it is known:** run `tests/tools/reductus_compare.py` (reductus 1.0.1 from PyPI, in its own
  environment with numpy, scipy, matplotlib and pillow; about 2 s). Public data only (`sample_data/NX_school/`).

## What was measured and what was only read

- **Read:** reductus 1.0.1 has no SPEC or Pilatus loader. `reflred/load.py` knows NCNR NeXus, Candor and
  laboratory `.raw`, `.ras` and `.xrdml` files. `xrrred` (X-ray reflectivity) reuses the same loaders and steps. So the issue's fallback was taken.
- **Measured:** the reader reads the scans. For each point the script takes the net counts N (signal box minus
  the mean of the two background boxes), their Poisson variance (signal + background/4), the monitor M (`Monc`),
  the absorber setting, Qz and the incident slit gaps. These go into reductus `ReflData` objects by hand. Then
  reductus's own steps run: `normalize` (monitor), `rescale`, `join`.
- **Not done:** reductus's direct-beam division (`divide_intensity`), footprint, dead time and resolution.
  NX has no direct beam at matching slits.

## The conventions next to each

| | Reader, legacy | Reader, joint (default) | reductus |
|---|---|---|---|
| R of a point | N/M, M = `Monc` | the same | N/M (`normalize`, monitor) |
| Monitor error | Poisson, as I²/M³ summed per pixel in each box. Background boxes' terms are added. | fixed 0.04 % (`errors.MonitorModel`) | Poisson, √M on the net count |
| Counting error | Poisson, per pixel | Poisson × 1.12 | Poisson, signal + background/4 |
| Absorber | not applied. The step is inside the fitted factor. | the same | not applied. Scales come from outside (below). |
| Scale of a scan | factor fitted on the overlap (`stitching`) | joint fit (`patching.joint_factor`) | given: the reader's factor, or the nominal foil step |
| Overlap | a's points kept. Each is averaged with f·b interpolated there (cubic), equal weights, σ = √(σa²+σb²)/2. | the same averaging, the joint factor | equal Qz merged as ΣN/ΣM. N, M are inferred from each point's R and σ. Other points are kept as they are. |
| Factor's error | folded into each point of b (no covariance in this curve) | the same | `rescale(dscale)`: folded in the same way |

**The overlap and the scale.** reductus puts scans on one scale with a direct beam at the same slits. NX has
none, so the scale was given from outside, in three cases:

- **legacy:** the reader's legacy factors, against the reader's legacy curve (legacy errors);
- **joint:** the reader's joint factors, against the reader's joint curve (default errors);
- **foils:** the calibrated foils' nominal step (`absorbers.calibrated(10 keV)`), against the joint curve.
  That is what reductus could do alone, from known attenuators.

So what is compared in each overlap is only the merge rule, at a scale both share. It is not a check of how
the reader finds the scale.

reductus's `join` ran with both tolerances 0: only exactly repeated target angles at equal target slits merge.
The divergence comes from the S1 and S2 gaps, with nominal distances; only equality matters. S1 opens from
0.02 mm (scans 6, 7) to 0.10 mm (8) and 0.20 mm (9). So, **as recorded**, reductus merges only join 6–7. At 7–8
and 8–9 it keeps both scans' points side by side. **Slits ignored** gives every scan the first scan's gaps, so
that all three joins merge. Each overlap has 5 points of the reader, 3 of them repeated in both scans.

## Scales (each scan on scan 6)

| Scan | Absorber | Legacy fit | Joint fit | Foils, nominal |
|---|---|---|---|---|
| 7 | 31 | 0.022934 ± 0.000084 | 0.02298 ± 0.00011 | 0.02311 ± 0.00036 |
| 8 | 24 | 0.0014797 ± 0.000012 | 0.0014816 ± 0.0000092 | 0.0015146 ± 0.000022 |
| 9 | 18 | 0.00015337 ± 0.0000007 | 0.00015359 ± 0.0000008 | 0.0001573 ± 0.0000025 |

The foils' step is 0.5 %, 2.2 % and 2.4 % above the joint fit. That is the P28 gap again (`absorber_steps`, C8).

## Differences, point by point at the reader's Qz

Normalisation alone (each scan before any join): R agrees to 2·10⁻¹⁶. σ of reductus over σ of the reader:

| Scan | Against legacy errors, median (min–max) | Against budget errors, median (min–max) |
|---|---|---|
| 6 | 1.077 (1.015–1.738) | 0.971 (0.908–1.817) |
| 7 | 1.069 (1.015–1.666) | 0.963 (0.908–1.673) |
| 8 | 1.047 (1.005–1.289) | 0.937 (0.898–1.174) |
| 9 | 1.005 (1.001–1.129) | 0.897 (0.893–0.989) |

- Against legacy: reductus's monitor term is (ΣN)²/M³ on the net count. The legacy term is Σ I²/M³ per pixel,
  which is much smaller where one pixel does not hold the spot. So reductus is up to 1.7 × larger at the bright
  low-Qz points. Both call the monitor Poisson.
- Against the budget: 1/1.12 = 0.893 where counting dominates. It is larger where reductus's √M monitor error
  (0.07–0.27 % here) outweighs the budget's 0.04 %.

Joined curves, reductus over the reader. |ΔR/R| is given as median / max, σ ratio as median (min–max), and
|ΔR|/σ_reader as median / max. n = 5 points in each overlap, 72 outside.

| Case | Slits | Region | \|ΔR/R\| | σ ratio | \|ΔR\|/σ |
|---|---|---|---|---|---|
| legacy | either | 6–7 | 0.17 % / 0.47 % | 0.83 (0.68–1.91) | 0.33 / 0.84 |
| legacy | recorded | 7–8 | 0.64 % / 1.38 % | 1.73 (1.68–1.78) | 0.74 / 1.76 |
| legacy | recorded | 8–9 | 0.48 % / 0.69 % | 1.87 (1.85–1.90) | 0.80 / 0.88 |
| legacy | ignored | 7–8 | 0.41 % / 0.92 % | 0.95 (0.85–1.76) | 0.54 / 1.13 |
| legacy | ignored | 8–9 | 0.32 % / 0.54 % | 0.74 (0.62–1.88) | 0.54 / 0.69 |
| legacy | either | outside | 0 / 2·10⁻¹⁶ | 1.01 (1.00–1.74) | 0 |
| joint | either | 6–7 | 0.07 % / 0.45 % | 0.84 (0.70–1.68) | 0.12 / 0.71 |
| joint | recorded | 7–8 | 0.67 % / 1.35 % | 1.69 (1.67–1.71) | 0.74 / 1.63 |
| joint | recorded | 8–9 | 0.47 % / 0.68 % | 1.69 (1.67–1.72) | 0.80 / 0.83 |
| joint | ignored | 7–8 | 0.47 % / 0.96 % | 0.77 (0.67–1.70) | 0.57 / 1.11 |
| joint | ignored | 8–9 | 0.31 % / 0.49 % | 0.80 (0.64–1.70) | 0.43 / 0.60 |
| joint | either | outside | 0 / 2·10⁻¹⁶ | 0.96 (0.90–1.82) | 0 |
| foils | either | 6–7 | 0.08 % / 0.30 % | 1.42 (1.34–1.68) | 0.15 / 0.41 |
| foils | ignored | 7–8 | 1.5 % / 2.1 % | 1.59 (1.36–2.54) | 1.75 / 2.49 |
| foils | ignored | 8–9 | 2.2 % / 2.4 % | 1.97 (1.52–2.74) | 3.11 / 3.91 |
| foils | either | outside | 2.2 % / 2.4 % | 1.82 (0.93–2.97) | — |

What the rows mean:

- **Outside the overlaps** both have the same counts and the same scale, so R is the same. The σ ratio is the
  normalisation's, diluted by the factor's error, which both fold in the same way.
- **Merged points** (3 per overlap): ΣN/ΣM weights each scan by its inferred counts. The reader weights a and
  f·b equally. reductus's σ is smaller there (ratio 0.6–0.85).
- **Points on one scan's grid only** (2 per overlap): reductus keeps a's point alone. The reader averages it
  with b interpolated between b's neighbours, which are not new data. So the reader's σ is about half of
  reductus's (ratio up to 1.9).
- **Slits as recorded:** at 7–8 and 8–9 nothing merges. reductus then has a alone and b's 3 repeated points as
  separate rows (93 points against the reader's 87).
- **Foils:** a scale from the nominal foils puts scans 8 and 9 2.2–2.4 % too high, against the overlaps. That
  is 3–4 σ of the reader at the 8–9 overlap.

reductus infers N and M from R and σ (M = R(R+1)/σ²). The input here has background subtracted, a rescale and
the factor's error folded in, so these are not the true counts. The factor's error then enters the merge as if
it were counting. This is reductus's rule as written, and it was not changed.

## What would make a fuller comparison possible

- A direct beam measured at each slit setting of the run, with the absorbers used. Then reductus's own
  `divide_intensity` sets the scale, and its scale can be checked against the reader's overlap fits.
- A SPEC/Pilatus loader for reductus (a `ReflData` subclass, as `xrawref.py`), so that its geometry, footprint
  and resolution steps run too. Today these are bypassed.
- For the overlap fit itself, a tool that fits overlaps (Mantid's `Stitch1D`, #282). reductus does not.
- The reader's covariance (`lss_core.uncertainty`) has no counterpart: reductus keeps the diagonal only.
