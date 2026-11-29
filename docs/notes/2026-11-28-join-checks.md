# Join checks in the reader: the slope change and the P29 flag (report only)

- **Date, who:** 2026-11-28, data session on the owner's PC (Reflection guy), asked by the owner: "Build your slope
  check and this current flagger too. Does p29 question matter when we fresnel normalize anyway?"
- **What was built:** `lss_core/joinchecks.py`, `Experiment.join_checks(scans)` and `Experiment.p29_check()`.
  Nothing changes a reduced number.
  - **Per join:**
    - the factor;
    - the truth where known (the foils, or 1 for the same absorber), with the step error and its pull;
    - the slit blades that moved, Monc/Monp, and the minutes between the overlap points;
    - **the slope change** (flagged at |z| ≥ 3);
    - **the P29 verdict**: a slit-change join whose step is about −ln(Monc/Monp).
  - **Per file:** the run is flagged when ≥ 3 slit-change joins have a median d / ln ratio in [−1.5, −0.5] and a
    median |d| ≥ 10 %.
  - Documented in `docs/SCRIPTING.md`, "Checking the joins".
- **Validation:**
  - **Synthetic** (`tests/test_joinchecks.py`): a pure scale gives no slope change (z of mean 0, SD about 1); a
    slope put on the later scan is recovered with its sign; constructed runs are flagged or not as built.
  - **On the 29 private survey files:** exactly the 4 later beamtimes 17c part 4 found are flagged, with 18–66 of
    their slit-change joins stepping by −ln ratio. All others "followed" (median steps −0.3 to −2.8 %).
  - **The three vibration-month files** have larger slit-change steps (−5 to −8 %) but are not flagged.
- **Does the P29 question matter with Fresnel normalisation?** Not for a stitched reflectivity curve with free
  joins.
  - **Why not:** dividing by R_F does not set the scale. The curve is normalised to its plateau, and each later
    scan is put on that scale by its own fitted factor, which absorbs a constant Monc error on the later scan.
    So which scan of a pair is "off" does not change the stitched curve.
  - **When it matters:**
    - comparisons across slit settings without a join (direct-beam or absolute normalisation, fluorescence or
      GID at other slits);
    - a foil prior across a slit change (the reader already refuses it);
    - a missed fraction that is not constant within the later scan: the join then absorbs only its overlap
      value.
  - Added to P29 in `docs/PHYSICS_ISSUES.md`.
- **How it is known:** tests, and a run on private files (`sample_data/private/xr/scripts/p29_check_all.py`).
  COMPARISONS C75.
- **Numbers that changed:** none.
