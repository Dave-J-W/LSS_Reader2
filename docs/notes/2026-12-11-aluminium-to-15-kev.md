# Aluminium foils assumed up to 15 keV, and the transmission of a setting as a tool

- **Date, who:** 2026-12-11, main man (asked by the owner).
- **The question:** given a SPEC readout such as `abs 52` or `abs 2` and the energy, what transmission does the
  reader say? It gave no factor above 10.52 keV. The owner: "Fix dumb 'returns no value' stuff (assume we use
  aluminum up to 15 keV). Then add the small absorber transmission tool."
- **Answer:**
  - `absorbers.AL_MAX_KEV` is 15 keV (was 10.52). From 2 to 15 keV, the window's "from E", `for_energy`,
    `factor_at` and `calibrated` give the calibrated foils with aluminium's μ/ρ at the energy. They are measured at
    10 keV and were checked against data only at 7.1–7.8 keV (`2026-12-02-measured-foils-hold-at-7-kev.md`).
  - Above 15 keV the reductions still use no factor: the foils there are copper (30 keV) of unknown thickness. A
    silent aluminium factor would be wrong by a large amount there.
  - `absorbers.transmission(E, n)` always gives a number from 2 to 100 keV. Above 15 keV the number is marked
    `aluminium_assumed`, and the printed note says it is right only if aluminium foils were in.
  - The command line is `python -m lss_core.absorbers ENERGY SETTING ...` (`docs/SCRIPTING.md`, "Absorbers and
    the known ratio"). Tools > Reflectivity patching > "Absorber transmission at a setting and an energy" runs
    the same.
- **Examples** (`python -m lss_core.absorbers 10 52 2`):

  | setting | foils in | Al thickness | T at 10 keV | T, nominal 50 µm per unit |
  |---|---|---|---|---|
  | abs 2 | 2 | 112.2 µm | 0.4519 ± 0.6 % | 0.4927 |
  | abs 52 | 4 + 16 + 32 | 2805.8 µm | 2.362 × 10⁻⁹ ± 1.5 % | 1.014 × 10⁻⁸ |

  The error is the run-to-run spread of the foils in, plus 0.5 % for one step's scatter. 2 × 10⁻⁹ assumes that
  the foils simply add: no attenuation that large was ever measured directly.

### Every setting at one energy

`python -m lss_core.absorbers 7.5` prints all 64 settings (the Tools item's variation).

- **How it is known:** `tests/test_absorbers.py`, `tests/test_gui_absfac_energy.py`.
- **Numbers that changed:** every unpatched value with absorbers in at 10.53–15 keV (the `OUTPUT_DECISIONS` row
  of 2026-12-11). None of the 8 280 scans in the local SPEC copies is in that band; 254 are above 15 keV.
