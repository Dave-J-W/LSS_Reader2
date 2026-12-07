# A pinhole GID map's cells sat at their bins' centres, but held the intensity at their pixels' mean 2θ

- **Date, who:** 2026-12-07, gidder (found while doing #498; fixed under #501).
- **Finding:** a cell of the pinhole GID map is ΣN/ΣW over the pixels that fall in its 2θ bin. That is the
  intensity at the pixels' weighted mean 2θ, not at the bin's centre, where the map puts it. With Det_Th steps
  of 0.1° and bins of 0.0363°, a step is 2.75 bins, so the pixels fall at a few phases of the bin and their
  mean is off its centre. On NX 11 + 12 the offset is 0.075 bin (median), 0.21 bin (95 %), up to 0.37 bin. On
  the #483 study's synthetic sets the rods read 0.0022–0.0024° low at the exact distance. That is 3 to 6.5
  times their fit σ, so 0–18 % of the sets held the truth within 2σ.
- **What changed:** `pinhole.join_levels` moves each interior cell to its bin's centre:
  - from its neighbours, I − o·(I₊ − I₋)/(x₊ − x₋), with each cell's x at its centre plus its own offset o
    (`pinhole.cell_offsets`, `info['two_theta_offset']`);
  - this is exact for an intensity linear in 2θ, and what is left is about o²/2 · I'';
  - the first and last bins keep their values;
  - the counting part of σ is unchanged (#448), and the join parts are scaled with the value;
  - the neighbours' counting noise is not in σ: 0.2 % of a cell's variance (median), 95 % within 1.7 % on
    NX 11 + 12, at most 20 % (`error_budget.GID_NOT_IN_SIGMA`).
- **Coverage now** (`docs/studies/gid_defaults_483/centres_498_summary.csv`, 90 sets per row):
  - **at the exact distance:** within 2σ 0.90–0.97 (before 0.00–0.18), pull SD 0.91–1.14 (before
    1.06–1.76);
  - **at the calibrated distance with its error in σ (#498):** within 2σ 0.91–0.98.
- **How it is known:**
  - run `python tests/tools/gid_centres_498.py` (`centres_498_summary.csv`; NX's numbers in
    `nx_centres_501.csv`);
  - noise-free, the rods are fitted within 0.0003° of their true centres (test; measured 0.00011°);
  - tests `tests/test_gid_centres_501.py` (a linear intensity lands on the bins' centres; the counts and the
    counting part are as before; the rods are fitted where they are);
  - `tests/test_synthetic_gid_pinhole.py::test_the_map_is_the_truth_binned_as_the_reader_bins_it`, whose
    binned truth is now on the centres.
- **Numbers that changed:** every interior cell of a pinhole GID map, and what is made from it (cuts, integrals,
  Save GID). On NX 11 + 12 (`nx_centres_501.csv`) a cell moved by 0.025σ (median), 0.15σ (95 %), up to
  0.70σ. The NX peak against its single frames read −0.16σ before and −0.09σ after. The join factor and the distance are unchanged. See
  the `OUTPUT_DECISIONS` row of 2026-12-07 on #501.
