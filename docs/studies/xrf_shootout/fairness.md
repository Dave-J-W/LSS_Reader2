# Is the shootout fair? What each method is told, what it assumes, and replicates with fits (#144)

The owner (2026-11-29): "I'd appreciate some pictures of replicates with fits. Are we using the same
constraints or assumptions with every fit library? Do some have an unfair advantage?"

So:
- one table of what every method is told and assumes (read from the code: `xrf_shootout.py`, `xrf_tune.py`);
- probes that take away one asymmetry at a time, run on both benches with the committed seeds (measured);
- pictures of three replicates per case with every method's fit (`xrf_replicates.py`, R1–R4).

Synthetic lines only; the blanks are the committed public ones. Scores count accurate conditions
(|bias| < 2 %): of 43 on synthetic spectra, of 96 on the five real blanks the tuning never saw.

    python -m engines.xrf_tune --out docs/studies/xrf_shootout/tune --stage probe,probe2 --jobs 28    # in xrf-fitbench
    python -m engines.xrf_tune --bench blanks --out docs/studies/xrf_shootout/tune --stage probe,probe2 --jobs 28    # in xrf-fitbench
    python -m engines.xrf_replicates --out docs/studies/xrf_shootout/replicates    # in xrf-fitbench

## The same for everyone

- **The spectra:** every method sees the same spectra, drawn with the same seeds.
- **What it is told:** the calibration, the beam energy, the elements present and the detector:
  - on synthetic spectra, the generator's own noise, Fano factor and escape;
  - on a real blank, the response measured on that blank.

  A user rarely knows these so well, so every method is flattered equally here.
- **Calibration:** each method is calibrated on its own clean twin (the same line and detector, no scatter),
  which removes each method's scale error. What remains is what scatter, neighbours and counts do.

## Where they differ (read from the code)

| | reader default (*Poisson fit + escapes removed*) | reader *+ fixed width* | XeRay | PyMca | PyXRF | Larch |
|---|---|---|---|---|---|---|
| fit window | main line ± 2 FWHM | the same | the same | 1.5 keV below the lowest line to the beam + 0.6 keV | the same | the same |
| background | quadratic | quadratic | straight line | SNIP strip (30 channels; 15 the option) | SNIP strip (0.5) | **none**: only an elastic and one Compton peak |
| lines modelled | one Gaussian at the main line | the same | the same | every line of every element present | the same, with tails | the same, Hypermet shapes |
| width | free, from the series' sum | fixed at the stated resolution (Fano 0.115) | free, each spectrum | **fixed** at the stated detector's | fixed | fixed |
| centre and calibration | centre free (sum) | the same | centre free ± 0.2 keV | zero and gain refined | fixed | fixed |
| Si escape peaks | stripped (Reed × the stated scale) | the same | not modelled | modelled | not modelled (its default is off) | modelled, scale free |
| weights | Poisson likelihood | the same | none | from the data | from the data | 1/√counts |
| series of 10 | **shape from the sum**, each spectrum linear | the same | each spectrum alone | each spectrum alone | shape from the sum | shape from the sum |
| can refuse | yes: a failed fit gives no number | yes | no | no | no | no |

## Do some have an unfair advantage? (measured: probes)

Each probe changes one thing and is scored on the committed seeds (`tune/probe_synthetic/`,
`tune/probe_blanks/`, `tune/probe2_*/`).

| asymmetry | probe | synthetic (43) | real, unseen (96) | verdict |
|---|---|---|---|---|
| the reader's default takes the shape from the series' sum | the same fit on each spectrum alone | 16 → 11 | 25 → 20 | **an advantage for the reader:** alone, its error bars become 1.3–1.8 × too small (pull SD 1.33–1.77) |
| the same, for the fixed width | each spectrum alone | 13 → 18 (14 counting only conditions with < 5 % refused) | 23 → 24 | none: with the width fixed, the sum adds nothing |
| PyMca's width fixed at the stated resolution | width free (SNIP 15) | 7 → 5 | 25 → **30** (10 keV: 0 → 5) | **a handicap for PyMca on real lines**, which are wider than the resolution on the 10 keV blank |
| the same, SNIP 30 | width free | 7 → 7 | 13 → 7 | none at SNIP 30 |
| full-spectrum window | PyMca SNIP 15 in the target's lines ± 1 keV | 7 → 8 (median \|bias\| 16 → 9 %) | 25 → 16 (9.2 keV: 12 → 0; 6.1 keV: 13 → 16) | mixed: helps at 6.1 keV and on synthetic spectra, fails at 9.2 keV |
| the same | PyXRF in the target's lines ± 1 keV | 4 → 2 | 13 → 17 (6.1 keV: 3 → 12) | mixed, as PyMca |
| Larch has no continuum | Larch's own background added (series path) | 3 → 1 (median \|bias\| 25 → 133 %) | 0 → 0 (56 → 267 %) | not what holds Larch back: its own background (default width) takes the line too |
| the reader can refuse | count only conditions with < 5 % of spectra refused | default 16 → 15 | 25 → 25 | negligible for the series fits |

- **The biggest advantage is the reader's series step.** Taking the width and centre from the sum of 10
  spectra is worth 5 conditions on each bench to the default fit. Its honest error bars depend on it.
  - PyXRF and Larch also get the sum in the shootout. XeRay and PyMca don't, because their tools fit
    spectrum by spectrum.
  - With the width fixed, the reader fitting each spectrum alone does as well (24 of 96).
- **The biggest handicap was PyMca's fixed width.** Given the width free, PyMca SNIP 15 is accurate in 30
  of the 96 unseen real conditions, the most of any method, against the reader's 25.
  - Its error bars: pull SD 0.83–1.43.
  - On synthetic spectra, where the stated width is exact, freeing it costs 2 conditions.
- **Larch's missing continuum** shows in the pictures: its curve drops to zero past its last line (R3, R4).
  But giving it Larch's own background makes it worse, not better (median |bias| 25 → 133 % synthetic,
  56 → 267 % real), because that background takes the line as well. Its weakness is its scatter model, as
  `tuning.md` found, not our setup.
- **Escape peaks:** the reader strips them with the same escape model the synthetic generator uses, a home
  advantage on synthetic spectra; on the blanks the escape is real and the scale measured. XeRay and PyXRF
  (by its default) don't model them. Not probed.
- **The fixed width's Fano factor** (0.115) is exact for the synthetic detector but not for the blanks
  (0.137 and 0.107). A small handicap for the reader's fixed width on real scatter. Not probed.

## Replicates with fits (R1–R4)

Three replicates (the committed seeds, the first spectrum of each series), every method's fit, the truth,
and the misses in noise units. The y axis follows the box (shaded), so the line can be seen.

![R1](replicates/R1_hard.png)

**R1, synthetic hard case (Zn K under a 10 keV beam):**
- The reader's default refuses all three spectra. With the width fixed it gives −2 to −14 %.
- XeRay's Gaussian takes the rising scatter for line (+520 to +569 %).
- PyMca's SNIP strip runs below the rising scatter (−18 to −44 %).
- PyXRF's scatter curve sits above the data under the line, so Zn goes to 0.
- Larch's own fit of the series' sum misses the rising side completely (the misses reach about +100σ),
  yet its Zn lands within −25 to +8 %.

![R2](replicates/R2_counts_100.png)

**R2, synthetic, Zn alone at 100 photons:**
- Every method scatters by ± 20–40 % between replicates, which is the counting noise.
- The full-spectrum fits run slightly below the flat 1-count background far from the line (misses mostly
  positive): data weights at counts of 0, 1 and 2.

![R3](replicates/R3_blank_LaL_6keV.png)

**R3, real blank at 6.1 keV with La L:**
- The family's minor lines sit at both edges of the box (the grey "background + line" curve).
- The reader's single Gaussian in the box doesn't model them and over-reads (+22 to +38 %; +6 to +22 % with
  the width fixed).
- PyMca models the whole family and lands within −6 to +20 %.
- PyXRF overshoots the line (+42 to +51 %).
- Larch's curve drops to zero beyond 5.08 keV: no continuum.

![R4](replicates/R4_blank_Zn_10keV.png)

**R4, real blank at 10 keV with Zn K:**
- The reader is within −4 to +7 % and PyMca SNIP 15 within +2 to +4 %.
- PyMca SNIP 30 is −18 to −23 % (its strip takes part of the line) and XeRay −17 to −23 %.
- PyXRF is −28 to −34 %.
- Larch is −38 to −40 %: its curve stops at 8.96 keV, and its misses reach 50σ.

The spectra, the fits and every number in the titles: `replicates/numbers.json`.

## What this changes

- **The shootout's ranking holds on synthetic spectra.** On real scatter it depended on one choice of ours:
  PyMca's fixed width. Larch's missing continuum was not what held it back.
- **With PyMca's width free,** PyMca SNIP 15 is the most accurate method on the real blanks the tuning never
  saw (30 of 96).
  - The owner's decision (2026-11-29, #248): PyMca SNIP 15 as an option only. This adds that its width
    should be free for real data.
- **Like for like:** `series.md` gives XeRay and PyMca the series step too (the owner, 2026-11-29).
- **The reader's default leans on its series step.** For a single spectrum, the fixed width is the better
  reader fit.
