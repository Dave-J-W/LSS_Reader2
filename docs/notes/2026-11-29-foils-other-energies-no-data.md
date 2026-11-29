# Absorber foils away from 10 keV: no joins to fit them; at 10 keV they were stable before 2019

- **Date, who:** 2026-11-29, GID guy on the owner's PC (#242), recorded by main man.
- **Answer:**
  - **No absorber-removing joins away from 10 keV in the owner's data.** That covers the 2025-12 to 2026-10 files
    and the pre-2019 archive. Every usable join is at 10.00 keV (409 + 206). At 30 keV there are 5 joins: four keep
    the absorber, and one adds it with χ²/dof ≈ 10⁵.
    - So whether the calibration carries to other energies (thickness, or impurity absorption, P28) stays open.
    - The reader keeps the nominal 50 µm Al per unit outside 9.70–10.30 keV.
  - **The 10 keV calibration held before 2019.** 206 independent pre-2019 joins give a common scale of
    1.0019 ± 0.0002 against `CAL_FOILS_UM` (the 2025–26 joins: 1.0000 ± 0.0001). The foil set's Al-equivalent
    thickness was the same within 0.2 %.
  - **What would settle it:** a few absorber-removing joins at a second energy, ideally one on each side of the Fe
    or Cu K edge (7.1 / 9.0 keV). That is a beamtime request (DATA_NEEDS row 25).
- **How it is known:** run (the data session's join counts and fit; counts and fitted numbers only).
- **Numbers that changed:** none.
