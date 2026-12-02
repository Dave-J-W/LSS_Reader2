# The foils measured at 10 keV also hold at 7.1–7.8 keV (DATA_NEEDS row 25, P28; from #150)

- **Date, who:** 2026-12-02, Reflection guy (data session), found while checking the EXAFS output (#150, #363).
- **The question:** the reader uses the measured foils (`absorbers.CAL_FOILS_UM`, 7.5 % above nominal, from
  389 joins at 10 keV) only at 9.70–10.30 keV, and the nominal 50 µm Al per unit elsewhere. That is because
  nobody knew whether the measured Al-equivalent thicknesses carry to other energies (DATA_NEEDS row 25; no
  absorber-removing joins exist away from 10 keV).
- **A second route to it:** energy scans with absorbers in. `Monc` is upstream of the foils, so the scatter
  around the incident energy (elastic and Compton, no edge) falls with the foils' transmission as the energy
  drops. Per scan, the measured value is the scatter's counts per `Monc` (window E − 0.45 … E + 0.15 keV,
  × real/live) over the last 15 points against the first 15. It is compared with the change of 1/T between
  the same points, predicted two ways. Across scans at several settings, the log-log slope of measured against
  predicted is 1 if the prediction is right.
- **Answer** (owner's PC, energy scans with the 7-element detector; ratios only):

  | Group (settings) | scans | slope, nominal 50 µm/unit | slope, measured foils at the energy |
  |---|---|---|---|
  | one run, 7.1–7.8 keV (4, 5, 7, 8) | 5 | 1.08 ± 0.01 | **1.00 ± 0.02** |
  | the same run, 7.1–7.7 keV (3, 4, 5, 6) | 14 | 1.05 ± 0.08 | 0.96 ± 0.08 |
  | another run, 7.1–7.8 keV (4, 6, 7, 8) | 29 | 1.29 ± 0.16 | 1.24 ± 0.15 |
  | another run, 6.8–7.5 keV (4–10) | 10 | 0.52 ± 0.15 | 0.48 ± 0.14 |

  - In the cleanest group the measured foils predict the change exactly, and the nominal ones are 8 % short,
    as at 10 keV (P28: each step attenuates 7–11 % more than nominal).
  - The last two groups mix samples and incidence angles (the scatter depends on both), and scatter more.
    The last one is not explained.
- **What it would mean:** the measured foils could be used with Al's μ(E) at all Al energies, not only
  9.70–10.30 keV. That changes the absorber factor of every non-patched value with absorbers in below
  9.7 keV (cuts, fluorescence, GID, EXAFS): × 1.08 per unit at 7.5 keV, 1.14 at 6.21 keV.
- **Owner, 2026-12-02:** "Yes, extend them". `absorbers.CAL_RANGE_KEV` is now every Al energy (2.00–10.52 keV);
  before and after values are in `docs/OUTPUT_DECISIONS.md` (2026-12-02).
- **Caveats:**
  - the scatter's own energy dependence (the monitor chamber's efficiency, air) is taken as the same at
    every setting, a constant factor of 1.7–1.9 across a scan;
  - one clean group, in one energy range (7.1–7.8 keV).
- **How it is known:** a run on the private energy scans (scratch scripts, not committed; ratios only); the
  predictions from `absorbers.factor_at` and `absorbers.Foils(energy_kev=E)`.
- **Numbers that changed:** every unpatched value with absorbers in at an Al energy outside 9.70–10.30 keV
  (`docs/OUTPUT_DECISIONS.md`, 2026-12-02).
