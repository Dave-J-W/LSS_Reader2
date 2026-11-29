# Is the reader using the best absorber estimate everywhere? (audit)

- **Date, who:** 2026-11-29, main man, asked by the owner ("are we using the best estimate for the absorbers
  throughout reader?").
- **The best estimate the reader has:**
  - **The calibrated foils:** six foils measured on 389 of the owner's joins at 10 keV (`absorbers.calibrated`,
    CAL_PROVENANCE; PHYSICS_ISSUES P28), used at 9.70–10.30 keV.
  - **Elsewhere:** the nominal 50 µm Al per unit (NIST SRD 126) at ≤ 10.52 keV. At 30 keV (Cu) no factor is known.
  - **Where a scale is measured** (Ref Patch), the measurement.
- **Uses it:**
  - **Ref Patch** (window and `exp.reflectivity`): the scale is fitted from the overlap. The calibrated ratio
    replaces it only where it is more precise and Monc/Monp is continuous (P29).
  - **The window's own reductions**, with "from E" on (the default) and the calibrated-foils preference on (the
    default): line/area cuts and Sum, background images, the MCA/XFNTR tab, the single GID view
    (`pilGIDData`). Window recipes write `absfac=absorbers.calibrated(10.0)`, so live remakes match.
  - `exp.dose` (default: calibrated, else nominal), and `exp.join_checks` (the truth).
- **Falls short:**
  1. **GID Patch applies no absorber factor at all**, in the window and in `exp.gid`, pinhole and legacy alike.
     **Measured:** NX scan 11's map is identical, element for element, with its frames at `#A` 12 or at `#A` 0.
     - The legacy path calls `plotHint(absnum=…)` without `absfac`, so the factor is 1. The pinhole weights are
       monitor × footprint × polarisation, with no absorber.
     - `gid.py`'s docstring says unscaled seams are "normalised by monitor and absorber".
     - A map at one setting has the right shape but its scale is off by A(n): ×99.7 at n = 12, calibrated.
       Maps at different settings are off from each other by their ratio. Frames at different settings in one
       map are combined without it.
  2. **Script defaults are nominal.** `exp.cut` and `exp.fluorescence` default to `absfac=ABSFAC_10KEV` (1.4247
     per unit), not the scan's energy as the window does.
     - At 10 keV, calibrated / nominal is 1.255 at n = 8, 1.426 at 12, 1.70 at 18, 1.96 at 24, 2.51 at 31,
       3.15 at 41 and 4.30 at 52 (computed).
     - A hand-written script gets the nominal factor; a window recipe does not.
  3. **Other energies use the nominal factor.** At 10 keV the nominal is 7.5 % too thin, and whether the
     calibration carries to other energies (thickness, or impurity absorption) is open (P28: needs joins at
     another energy).
  4. **Energy scans with absorbers in** take the factor at the header energy for every point (F101, not
     built). The owner gave ×1.7 across 100 eV at n = 52.
- **How it is known:** reading (every `absfac`, `attenuation` and `calibrated` call). Run: the GID check above
  and the factor table, `absorbers.calibrated(10.0).factor(n)` against `1.4247**n`.
- **Numbers that changed:** none (an audit).
