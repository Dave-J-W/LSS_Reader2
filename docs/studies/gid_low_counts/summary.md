# A faint GID map cell's error bar, and the sums of faint cells (#448)

**Question** (#448, from main man's check of 2026-12-06): the public NX school GID map (scans 11 + 12, the pinhole
patch, no background frame) has σ = 0 in 8540 of its 53262 cells (16.0 %). Is a faint cell's error bar honest,
and what should be written instead?

**How a cell's σ is made.** Each (2θ, β) cell is I = ΣN / ΣW: N the raw counts of every pixel of every frame that
falls in the cell, W what the reader divides by (monitor × area × polarisation × column response × join factors).
Its counting error is √ΣN / ΣW, so a cell that counted nothing had σ 0. The joins' part is proportional to I, so it
is 0 there too.

**Answer.**
- **One cell.** √ΣN / ΣW holds the truth 12–46 % of the time below 1 expected count, against the 68.27 % it
  claims. The reader now adds one count's variance to a cell of 0–3 counts, σ = √(ΣN + 1) / ΣW (`pinhole.LOW_COUNTS`
  = 3.5, the threshold of reflectivity's C111). That is the flat-prior posterior for the cell's rate.
  - It holds the truth 96–99 % of the time below 1 count and 67–73 % from 1 to 4 counts.
  - A cell of 4 counts or more writes the σ it wrote before; the coverage is unchanged from 6 expected counts.
  - No cell has σ 0.
- **Sums of cells** (an integral over β or 2θ, a cut, the error window's integrals). They add one count once,
  where the sum's own counts are under 3.5 (`gid.block_floor`), not each faint cell's. That count is the largest
  one-count σ among the block's cells, so that while a sum stays under 3.5 counts, adding a cell never shrinks its
  error. Past 3.5 counts the count goes, as a single cell's does at 3.5.
  - Per cell, the count would be added once for every faint cell. 16 rows of 6–10 counts in all would read σ
    1.77 times too large and hold the truth 92 % of the time, and 64 rows of 1–2 counts 6.8 times.
  - With the count added once they read 0.99 times the right size and hold it 67 %. From 0.5 to 2 counts in all
    they read 1.26–1.59 times their true σ (70–96 %), on the safe side.
  - A sum past 3.5 counts can read a smaller σ than one of its cells: an empty cell, barely exposed, whose one
    count is large. Such sums are rare (0.2–1.5 % of the sums) and hold the truth 63–75 % of the time, at a median
    0.88–1.02 times their true σ, so the floor is not raised to that cell's σ (below).
  - On NX 11 + 12 no integral changes: the faintest holds 9.95 counts.
- **On the Q grid** the parts are interpolated one by one. Their quadrature sum is at most the interpolated σ, so
  each cell's floor there is the rest of σ, √(σ² − counting² − join²). A cut one row wide is then that row's σ,
  exactly.

The over-coverage below 1 count (96–99 %) is the price of writing one count for a cell that counted nothing.
- Below 0.38 expected counts a cell counts 0 more than 68 % of the time. So any rule covers the truth either more
  than 68 % of the time (when σ(0) reaches the truth) or less than 32 %, and no σ can give 68 % there.
- From 0.38 to 1 count, a σ(0) smaller than the truth would hold it at most 32–63 % of the time (1 − e^−λ).
  √ΣN is nearer 68 % in the 0.5–1 bin (46 %, against 96 %), but it writes σ 0 for every cell that counted nothing,
  and its coverage falls to 0 as the truth does.

## The slides

| Slide | What it shows |
|---|---|
| ![](slide1_a_faint_cell.png) 1 | How often a cell's I ± σ holds the truth against its expected counts: exact Poisson curves for √ΣN (before), one count below 3.5 (the reader now) and one count always, with synthetic maps through the reader's patch on top; what a cell of 0–5 counts writes; the counts per cell of the public NX 11 + 12 map |
| ![](slide2_sums_of_cells.png) 2 | Blocks of 1, 4, 16 and 64 β rows: how often a sum's σ holds the truth, and how large it is against the sum's true σ, with the counting parts only (before), each cell's σ in quadrature, and one count per faint block (the reader now) |

Made by `python tests/tools/gid_low_counts.py` (about 5 minutes: 100 synthetic maps at each of two count levels).

## What a cell writes

σ in counts (σ × ΣW / the mean monitor):

| Counts in the cell | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| before, √ΣN | 0 | 1 | 1.41 | 1.73 | 2 | 2.24 |
| now, √(ΣN + 1) below 3.5 | 1 | 1.41 | 1.73 | 2 | 2 | 2.24 |

With a background frame (#466) the cell's counting variance is N + k²σ_B², and the count is added where that is
under 3.5.

## Coverage of one cell

How often I ± σ holds the truth, on synthetic maps through the reader's patch (`cells.csv`; the cells binned by
their expected counts; 100 maps at each of two count levels, 115 700 cells a map, 0.009 to 916 expected counts a
cell; 1–99 %: 0.038 to 88 at the lower level, 0.15 to 353 at the higher):

| Expected counts | 0–0.25 | 0.25–0.5 | 0.5–1 | 1–1.5 | 1.5–2 | 2–3 | 3–4 | 4–6 | 6–10 | 10–30 |
|---|---|---|---|---|---|---|---|---|---|---|
| before | 12 % | 25 % | 46 % | 62 % | 72 % | 61 % | 66 % | 67 % | 67 % | 68 % |
| now (below 3.5) | 99 % | 99 % | 96 % | 67 % | 72 % | 73 % | 72 % | 69 % | 67 % | 68 % |
| one count always | 99 % | 99 % | 96 % | 67 % | 75 % | 74 % | 73 % | 71 % | 70 % | 69 % |

The exact Poisson coverage agrees (`exact.csv`, 4000 points from 0.005 to 30 counts):
- √ΣN: 0–55 % below 1 count (it goes to 0 with the truth), at worst 30 % at 0.5–1.5 counts and 53 % at 1.5–10.
- The reader's rule: 92–100 % below 1 count, at worst 61 % at 0.5–1.5, 60 % at 1–4 and 59 % at 1.5–10. From 6
  counts it is √ΣN's.

Other forms were tried on the exact curves and dropped:
- max(√ΣN, 1): at worst 55 % at 0.5–1.5 counts and 53 % over 0.5–10 (from 1 count it is √ΣN);
- Jeffreys' √(ΣN + ½): at worst 47 % at 0.5–1.5 counts.

## Coverage of sums

Blocks of rows along β, at every 2θ (`blocks.csv`). Coverage, and σ written over the sum's true σ (√Σ of each
cell's true counting σ², from the noiseless patch):

| Expected counts in the block | 0.5–1 | 1–2 | 2–3.5 | 3.5–6 | 6–10 | 10–30 | 30–100 |
|---|---|---|---|---|---|---|---|
| before (counting parts), 16 rows | 47 %, 0.70 | 66 %, 0.84 | 65 %, 0.93 | 66 %, 0.97 | 67 %, 0.98 | 68 %, 0.99 | 68 %, 1.00 |
| each cell's σ, 16 rows | 100 %, 4.78 | 100 %, 3.51 | 99 %, 2.64 | 97 %, 2.13 | 92 %, 1.77 | 83 %, 1.39 | 72 %, 1.10 |
| now (one count per faint block), 16 rows | 96 %, 1.59 | 74 %, 1.33 | 73 %, 1.14 | 70 %, 1.03 | 67 %, 0.99 | 68 %, 0.99 | 68 %, 1.00 |
| each cell's σ, 64 rows | — | 100 %, 6.75 | 100 %, 4.98 | 100 %, 3.94 | 100 %, 3.08 | 96 %, 2.15 | 86 %, 1.49 |
| now, 64 rows | — | 70 %, 1.26 | 71 %, 1.13 | 71 %, 1.04 | 68 %, 0.99 | 68 %, 0.99 | 68 %, 1.00 |

## Sums whose σ is below one of their cells'

Past 3.5 counts a sum adds no count, so it can read a smaller σ than one of its own cells: an empty cell, barely
exposed (a small ΣW), whose one count is large. That cell's σ is conservative for its rate: a cell so little
exposed holds a tiny share of the sum's truth. How do such sums do (`below_a_cell.csv`, the reader's σ, joins
included)?

| Sums | How many (of all) | Holds the truth | σ / true σ, median (5–95 %) |
|---|---|---|---|
| 4 rows along β | 32 510 (0.56 %) | 75 % | 1.02 (0.71–1.60) |
| 16 rows | 3185 (0.22 %) | 68 % | 0.90 (0.56–1.46) |
| 64 rows | 578 (0.16 %) | 63 % | 0.88 (0.59–1.30) |
| a whole row along 2θ (an integral over 2θ) | 1942 (1.5 %) | 67 % | 0.97 (0.88–1.15) |

They hold the truth about as often as all sums do, so their σ is left as it is. The 64-row sums read 63 %, but they
are few (about 3 a map) and the same few blocks recur in every map, so they are not 578 independent checks. On the
public NX 11 + 12 map, 30 of the 807 integrals over 2θ (none of the 66 over β) read a σ below their largest
cell's, down to 0.17 of it (`nx.csv`); #448 changes none of them.

## The public NX 11 + 12 map

From `nx.csv`:
- **σ 0:** 8540 of 53262 cells before, none now.
- **One count added:** 31 339 cells (58.8 %), the cells of 0–3 counts. On those with 1–3 counts σ rises by 1.23
  times (median).
- **Integrals:** none of the 66 over β and 807 over 2θ changes. The faintest holds 9.95 counts (over 2θ; over
  β 392).

## 10 maps per level is a quick look

`--repeats 10` gives both slides in about half a minute (27 s, measured 2026-12-06). The cells' coverage then
moves by 0.2 points at most, the 16-row blocks' by up to 2 and the 64-row blocks' by up to 5 (bins of few
blocks). The pattern stays, but for the sparsest bin: with 10 maps the 64-row blocks of 1–2 counts read 65 % with
the count added once. The numbers above are from 100 maps per level.

## Limits

- The truth is the noiseless patch of the same frames, so the column response and the joins are the reader's own
  fits on each noisy map. Their scatter is in the comparison but not in σ. From 10 counts a cell it costs nothing
  measurable (68 %).
- The synthetic maps have no background frame, so the threshold on N + k²σ_B² (#466) is not exercised here.
- The legacy patch (`GIDParams.pinhole` off, a preference) is not changed. On NX 11 + 12 it still writes σ 0 in
  7291 of its 34 153 cells (21 %), each a cell that counted nothing (measured 2026-12-06).
- Feldman–Cousins intervals (#448's question) are not used for the map. A map cell needs one symmetric σ for the
  saved files and the fits downstream. The flat-prior count gives that. From 1 count up it holds the truth 67–73 %
  of the time averaged over the synthetic cells; at a single expected count the exact coverage dips to 59–61 %
  between 1 and 10 counts, as √ΣN's does to 53 %.
