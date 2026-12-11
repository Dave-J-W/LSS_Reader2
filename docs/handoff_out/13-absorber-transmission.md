# Hand-off 13: the absorber transmission of a SPEC setting, for another agent (2026-12-11)

For an agent that needs to know what the ChemMatCARS 15-ID-C absorber foils let through: a SPEC readout such as
`abs 52`, or the `#A` line of a scan, at a beam energy. LSS_Reader2 holds the calibrated foils and a small
command for it.

## What to run

From the root of an LSS_Reader2 clone (`lss_core/absorbers.py` uses only Python's standard library, so any
Python 3 works; it needs neither the reader's environment nor numpy):

    python -m lss_core.absorbers 10 abs 52 abs 2        # energy in keV, then one or more settings
    python -m lss_core.absorbers 1.23984 --angstrom 52  # energy from SPEC's #W wavelength (Å)
    python -m lss_core.absorbers 10                     # every setting, 0-63
    python -m lss_core.absorbers 10 52 --json           # one JSON object per line, for a program

Settings may be written `52`, `abs 52`, `abs52` or `2,52`. The exit code is 0, or 2 for a setting outside 0–63 or
an energy outside 2–100 keV, with the reason on stderr.

From Python, with the clone on `sys.path`:

    from lss_core import absorbers
    r = absorbers.transmission(10.0, 52)
    r['transmission'], r['rel_error']        # 2.362e-09, 0.0150

## What comes back

| key | meaning |
|---|---|
| `energy_kev` | the energy used, rounded to 10 eV (1.24 Å is 9.9987 keV, used as 10.00) |
| `setting` | n, the SPEC absorber setting |
| `foils` | the foils in, by their weight in units: n is their sum (52 → `[4, 16, 32]`) |
| `thickness_um` | their calibrated aluminium-equivalent thickness, µm |
| `transmission` | T, the fraction of the beam let through (1 at n = 0) |
| `rel_error` | T's relative error, 1 sigma (0 at n = 0) |
| `factor` | 1/T: what a count measured at setting n is multiplied by |
| `nominal_transmission` | T with the nominal 50 µm Al per unit, for comparison only |
| `aluminium_assumed` | True above 15 keV: see the limits |
| `note` | one line saying which of the two cases applies |

Examples at 10 keV: abs 2 → T = 0.4519 ± 0.6 %; abs 52 → T = 2.362 × 10⁻⁹ ± 1.5 % (nominal 0.4927 and
1.014 × 10⁻⁸).

## Where the numbers come from

- **The foils:** six binary-weighted foils, so setting n puts in foil k when bit k of n is set. Their thicknesses
  were fitted to 389 joins between reflectivity scans at 10 keV on the owner's data, 2025-12 to 2026-10, keeping
  only joins where Monc/Monp did not change. The result is about 7.5 % thicker than nominal: 54.7, 112.2, 218.0,
  432.1, 862.7 and 1725.1 µm of Al (`absorbers.CAL_FOILS_UM`; the fit is `tests/tools/foil_fit_from_joins.py`).
- **Other energies:** T = exp(−μ Σ t_k), with μ = μ/ρ·ρ of aluminium at the energy, from NIST SRD 126.
- **The error:** the run-to-run spread of each foil in (leave-one-run-out over 17 runs), in quadrature, plus
  0.5 % for one step's scatter about the fit.

## Limits: read before quoting a number

- **Aluminium up to 15 keV** is the owner's assumption (2026-12-11). The foils are known to be aluminium up to
  10.52 keV, and the calibration was checked against data only at 7.1–7.8 keV.
- **Above 15 keV the foils are not known** (copper at 30 keV, thickness not known). The command still prints a
  number with `aluminium_assumed: true`; it is right only if aluminium foils were in. The reader's own reduction
  uses no factor there.
- **Very large attenuations are computed, not measured.** 2 × 10⁻⁹ at abs 52 assumes that the foils simply add.
  No attenuation that large was measured directly; a pinhole or a leak around a foil would let more through.
- **The error assumes one step.** Above Qz = 0.25 Å⁻¹, the joins scatter 3.2 times more than this error
  (`absorbers.CAL_HIGH_QZ_SCALE`); `Foils.step(n_a, n_b, qz=...)` applies that factor for a step between two
  scans.

## More

- `docs/notes/2026-12-11-aluminium-to-15-kev.md` (this change) and `docs/notes/2026-12-02-measured-foils-hold-at-7-kev.md`.
- `docs/SCRIPTING.md`, "Absorbers and the known ratio".
- In the reader's window: Tools > Reflectivity patching > "Absorber transmission at a setting and an energy".
