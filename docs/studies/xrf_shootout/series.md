# Every library on the same footing: the series' sum first, then each spectrum (#144)

The owner (2026-11-29): "why not compare all libraries on the same conditions? That is, summing the multiple
spectra to get constraints before struggling to fit the low signal ones".

In the shootout so far:
- the reader, PyXRF and Larch fit the sum of each series of 10 spectra for the shapes (widths, centres,
  scatter), then each spectrum with only the amplitudes free;
- XeRay and PyMca fitted every spectrum alone.

`fairness.md` measured what that is worth to the reader: 5 conditions. Here XeRay and PyMca get the same step,
and every method is scored like for like. Synthetic lines only; the blanks are the committed public ones.

    python -m engines.xrf_tune --out docs/studies/xrf_shootout/tune --stage series --jobs 28    # in xrf-fitbench
    python -m engines.xrf_tune --bench blanks --out docs/studies/xrf_shootout/tune --stage series,series_line --jobs 28    # in xrf-fitbench
    python -m engines.xrf_replicates --out docs/studies/xrf_shootout/replicates --mode series    # in xrf-fitbench

## The series step for XeRay and PyMca (`xrf_tune.xeray_series`, `pymca_series`)

- **XeRay:**
  - Its own fit (Gaussian on a straight line, unweighted, its bounds) of the series' sum fixes the centre and
    width.
  - Each spectrum is then the Gaussian's height and the straight line, unweighted, within XeRay's bounds, as
    XeRay fits.
  - Error from that fit, scaled by its misfit.
- **PyMca:**
  - Its full fit of the sum gives every component's curve (each element's lines at their ratios, the Rayleigh
    and Compton peaks) and its continuum.
  - Each spectrum is then the components' amplitudes, with Poisson weights from the sum's model (two passes),
    as its batch tools fit a map with the shapes fixed.
  - PyMca subtracts its continuum rather than fitting it. So the sum's continuum, scaled by the spectrum's
    share of the series' counts, is held fixed (*continuum fixed*).
  - Also run with the continuum's amplitude fitted (*continuum free*).
- **The others** are unchanged: the reader, PyXRF and Larch already did this.

## Results (measured, committed seeds)

Accurate conditions (|bias| < 2 %): of 43 synthetic, and of 96 on the five real blanks the tuning never saw
(the blank's elastic line shape, and C69's real line shape). The pull SD is over the accurate real
conditions (1 is honest). The false signal is the median |photons| per 100 box counts on the bare blanks. The
last column is the worst point of the hard XFNTR curve.

| method (all with the series step) | synthetic | real | real, real line shape | pull SD (real) | false signal | hard XFNTR curve |
|---|---|---|---|---|---|---|
| reader default (*Poisson fit + escapes removed*) | **16** | 25 | 19 | 0.97–1.18 | 9.3 | **1.4 %** |
| reader *+ fixed width* | 13 | 23 | 12 | 0.89–1.06 | **3.7** | 1.7 % |
| XeRay | 13 (each alone: 11) | 4 (4) | 0 | 0.91–1.32 | 69 | 18 % |
| XeRay ± 1.5 FWHM | 13 | 8 | 0 | 0.84–1.26 | 44 | 8 % |
| PyMca SNIP 30, continuum fixed | 5 (each alone: 7) | 12 (13) | 11 | 1.00–1.21 | 13.5 | 7 % |
| **PyMca SNIP 15, continuum fixed** | 10 (each alone: 7) | **30** (25) | **22** (22) | 0.88–1.10 | 4.8 | 27 % |
| PyMca SNIP 15, width free, continuum fixed | 9 (each alone: 5) | **31** (30) | 19 | 0.97–1.08 | 4.3 | 27 % |
| PyMca SNIP 15, continuum free | 4 | 6 | 11 | 0.95–1.04 | 3.6 | 24 % |
| PyMca SNIP 30, continuum free | 9 | 0 | 0 | – | 19.8 | 77 % |
| PyXRF (as in the shootout) | 4 | 13 | 13 | none | 18 | 41 % |
| PyXRF SNIP 4 | 6 | 12 | 12 | 0.95–1.28 | 19 | 23 % |
| Larch (as in the shootout) | 3 | 0 | 2 | none | 3.8 | 21 % |
| Larch, second Compton peak | 1 | 6 | 3 | 7.9–46 | 2.1 | 5 % |

By energy (unseen real blanks, the blank's elastic shape):

| | 10 keV (16) | 9.2 keV (32) | 6.1 keV (48) |
|---|---|---|---|
| reader default | 5 | 15 | 5 |
| reader fixed width | 6 | 15 | 2 |
| PyMca SNIP 15, each spectrum alone | 0 | 12 | 13 |
| PyMca SNIP 15, series, continuum fixed | 7 | 10 | 13 |
| PyMca SNIP 15, width free, series, continuum fixed | 6 | 8 | 17 |

- **On real scatter, PyMca leads once every method has the series step.**
  - SNIP 15, continuum fixed: 30 of 96 unseen conditions (31 with the width free), against the reader's 25.
  - It has the smallest median |bias| (3.3 %), honest error bars (pull SD 0.88–1.10, where alone they ran to
    1.42) and half the false signal of the reader's default (4.8 against 9.3).
  - The sum also rescues it at 10 keV: 7 of 16, where alone it had 0.
- **On synthetic spectra the reader still leads** (16 of 43, against PyMca's 10 and XeRay's 13).
- **On XFNTR curves the series step hurts PyMca** (worst point 27 %, against 9 % alone and 1.4 % for the
  reader). Along a curve the scatter under the line changes from point to point. A continuum and scatter
  shapes fixed from the sum no longer fit the outer points, while the reader's quadratic background in the
  box is refitted at every point.
- **XeRay:** the sum mends it at low counts (30 photons: +35 % → +1 %). It doesn't change its failures under
  scatter, whose cause is its model, not its noise (hard case +529 % either way).
- **PyMca's continuum free** fixes its low-count bias on synthetic spectra but trades the continuum against
  the line under scatter. It is worse everywhere on real data.
  - A finding along the way (measured): PyMca's own fit of a sparse sum reads the line high, +13 % at 100
    photons and +38 % at 30. Its SNIP strips too little of a background of a few counts per channel.

## Pictures (S1–S4)

The cases of R1–R4 (`fairness.md`), with XeRay and PyMca now taking their shapes from the sum.

![S3](replicates/S3_blank_LaL_6keV.png)

- **S3, the 6.1 keV blank with La L:** PyMca SNIP 15 from the sum lands at −4, −2 and +2 % on the three
  replicates. SNIP 30 from the sum overshoots (+38 to +42 %): its strip leaves scatter that the line then
  takes.

![S4](replicates/S4_blank_Zn_10keV.png)

- **S4, the 10 keV blank with Zn K:** PyMca SNIP 15 from the sum gives −7 to +3 %. The reader gives −5 to +7 %.

S1 (`replicates/S1_hard.png`) and S2 (`replicates/S2_counts_100.png`) show the synthetic cases. Every number
in the titles: `replicates/numbers_series.json`.

## What this changes

- **With every method on the same footing:**
  - PyMca SNIP 15 (shapes from the sum, its continuum held) is the most accurate on real scatter. Its error
    bars are honest and its false signal is low.
  - The reader's default stays the most accurate on synthetic spectra and on XFNTR curves.
- **For the option the owner approved (PyMca SNIP 15, #248):** run it the series way (the sum's shapes, each
  spectrum's amplitudes). That gains 5 real conditions and makes its error bars honest, but only for a series
  whose scatter doesn't change along it: not across an XFNTR curve.
- **Kept:** every earlier test, with the same seeds. Numbers: `tune/series_synthetic/`, `series_blanks/`,
  `series_blanks_line/`.
