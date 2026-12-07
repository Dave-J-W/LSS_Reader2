# The GID join read low under a narrow beam: each level's light had its own scale

- **Date, who:** 2026-12-07, gidder (#489, found by the #483 study).
- **Finding:** with the response 'beam', each Qz level's light along the beam axis, R(x), was normalised to mean
  1 over the stretch that level lights. The arm moves those stretches. Under a narrow beam the mean light over
  them differs, so each level's map carried another scale of the same light, and the join between levels took
  up the difference. On the #483 study's synthetic sets under NX 11's beam the join read −2.45 to −2.42 % low,
  and no set fell within its error.
- **What changed:** the second and later levels' R(x) is matched to the first level's over the stretch every
  level lights, less two bins at each end (`pinhole.common_beam_stretch`, `shared_light`,
  `BEAM_NORM_MARGIN_MM`).
  - **The join:** it now reads −0.03 to +0.04 % under the NX beam and −0.06 to +0.05 % under uniform light.
  - **Its scatter** is smaller (pull SD 0.58–0.84), so its unchanged error now errs large.
  - **The end bins** are lit by few columns and move with the distance. Matched over them, a header 5 mm long
    left uncalibrated put the join +1.8 % off under uniform light, against −0.12 % without them.
  - **The map:** the first level is unchanged, and so are the patched map and its σ. The join absorbed the scale
    before and still does. NX's map agrees to 1e-15.
- **Limit:** on real data the levels' light differs in shape. NX's R2/R1 runs 0.85–1.14 across the stretch, which
  the generator does not draw (#500). The factor then depends on the stretch it is matched over: 1.024–1.045 for
  0–5 mm off each end. That is about ±1 % on the join, read as the levels' scale ratio.
- **How it is known:**
  - run `python tests/tools/gid_defaults_483.py` (`conditions.csv`, `nx.csv`, `nx_light.csv`,
    `nx_light_margins.csv`);
  - the margin 0 run, the same tool with `BEAM_NORM_MARGIN_MM` 0, was not committed;
  - tests `tests/test_gid_defaults_483.py::test_the_levels_share_one_scale_of_the_light`,
    `::test_a_beam_profile_is_what_the_response_beam_follows`.
- **Numbers that changed:** NX 11 + 12's join at the defaults, 1.1623 ± 0.0146 → 1.2038 ± 0.0151 (the
  `OUTPUT_DECISIONS` row of 2026-12-07 on #489). The patched map and its σ are unchanged.
