# 2026-12-26: how the absorbers are taken out, experiment by experiment

The owner, on the "Monitors and detectors" dialog (#918, the norm badge's dialog for the Experiment layout; its core
is #921):

> "I'm still not sure how absorber correction works across the whole reader. Add some details about that to the
> monitor panel."
>
> "I think there was a lot of discussion about gid frames and absorber correction, which mainly comes into play when
> comparing line cuts taken at different absorbers."

This was read in the code on 2026-12-26, with the earlier notes it cites. Nothing was measured for this note; the
measurements quoted are those notes'.

## The factor
- **The setting:** SPEC's `#A` gives the setting n, 0 to 63. It is a sum of six binary foils of 1, 2, 4, 8, 16 and
  32 units.
- **The factor:** a count at setting n is multiplied by 1/T(n) = exp(μ Σ t_k), summed over the foils in
  (`absorbers.Foils`).
  - t_k are the six calibrated Al-equivalent thicknesses, 54.7 to 1725.1 µm, fitted on 389 of the owner's joins at
    10 keV.
  - μ is aluminium's attenuation at the scan's energy: Beer–Lambert, with μ/ρ from the
    [NIST X-ray mass attenuation coefficients, SRD 126](https://physics.nist.gov/PhysRefData/XrayMassCoef/ElemTab/z13.html)
    (doi:10.18434/T4D01F).
- **The energies:** the factor is used at every energy up to 15 keV, where aluminium is assumed (the owner,
  2026-12-11).
  - Energy scans with absorbers in confirmed the thicknesses at 7.1 to 7.8 keV
    (`docs/notes/2026-12-02-measured-foils-hold-at-7-kev.md`).
  - Above 15 keV no factor is known (copper foils at 30 keV), so a scan with absorbers in is refused until a factor is
    given.
- **With the preference "Absorber foils" off:** 50 µm of aluminium per unit at the energy.
- **Its error:** none of its own (`errors.py`; the owner, 2026-11-17). The exception is the patch's foil prior, where
  the foils' run-to-run spread and a 0.5 % step scatter enter.

## Which experiments take it out
Monc sits upstream of the absorbers (the owner, 2026-11-17 and 2026-11-24). Monp sits upstream of S1, and so of Monc
(`monitordoubt.py`). So dividing by either monitor leaves the absorbers in.

| Experiment | The absorbers | Where |
|---|---|---|
| Reflectivity | No factor per point. The patch measures each join's scale from the overlap and combines the calibrated foils' ratio with it as a prior (the default since #395), except across a slit change or where the two disagree by more than 3σ. R is then set to 1 below Qc | `Experiment.reflectivity(foil_prior=True)` |
| GIXOS, GISAXS | × 1/T(n) per frame, from each scan's energy | `Experiment._frame_normalised` |
| GISAXS, raw-counts preference | not taken out, and no monitor either | `gisaxs_frame(raw_counts=True)` |
| Fluorescence | × 1/T(n) per spectrum. An MCA scan's setting is the last `#A` above it | `Experiment._normalised`, `fluo.absorber_factor` |
| GID maps and their cuts | Not taken out by default: per monitor, as collected (the owner, 2026-11-29: "for now only warn on mixed settings"). A warning shows when one map mixes settings, in both windows. "absorbers out" (× 1/T(n)) and "per incident photon" exist in the core and in the old GID patching worksheet's Normalise box; the layout reaches that box only through the docked worksheet | `GIDParams.normalise`, `gid.absorber_note` |
| Alignment | not taken out: a curve is its y column over its monitor column, as recorded | `Experiment.curve` |

## The owner's point: GID cuts at different absorber settings
- **Measured on 2026-11-29:** NX scan 11's map is identical, element for element, with its frames at `#A` 12 or at
  `#A` 0 (`docs/notes/2026-11-29-absorber-estimates-audit.md`).
  - So a map at one setting has the right shape, but its scale is low by 1/T(n): a factor of 99.7 at n = 12 with the
    calibrated foils.
  - Within one map at one setting nothing is wrong, since the joins between scans absorb any difference. That is the
    manual's reason for the default.
- **So:** cuts from two maps taken at different settings differ by the ratio of their 1/T(n), and they don't compare
  until the absorbers are taken out.
- **The invariant at stake** is I17 (`docs/physics_notes.md`): the normalised value doesn't depend on the absorber
  setting.
  - It is tested for fluorescence (`test_fluorescence_absorber.py`).
  - GIXOS and GISAXS use the same arithmetic. That was read, not tested.
  - GID per monitor lacks it, by the owner's choice; "absorbers out" restores it.

## In the mockup
The Monitors tab gets an "Absorbers" block: the table above in short, the factor in one line, and a proposed tick
"Take them out of GID maps too", off as today.

## Fixed with this note
The manual (`02_normalisation.md`, `14_troubleshooting.md`, `glossary.md`) said the calibrated foils apply up to
10.52 keV. Since 2026-12-11 the code has used them up to 15 keV (`absorbers.AL_MAX_KEV`). Chapter 2 also now says
that cuts from GID sets at different settings differ by their absorbers' ratio, and where to take the absorbers out.

## The owner's other answers today
- **Between sessions:** the Monitors tab's choice is remembered, and the norm badge turns amber whenever it isn't
  Monc with the gain correction.
- **Monp's gain:** the files record only Monc's (`#M Monc Gain`), so the Monp gain tick is greyed out with a note.
  Monp's error is the same 0.04 %.
- **Alignment:** the owner noted that alignment scans often use Monc as a detector, and asked to see Alignment's own
  Monitor row. It was shown, from the real widget on NX scan 5; the decision is open.
