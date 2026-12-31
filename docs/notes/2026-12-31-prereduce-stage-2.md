# 2026-12-31: pre-reduction stage 2, the factors worked out in one place (#934)

Stage 2 of the pre-reduction refactor ([#929](https://github.com/Dave-J-W/LSS_Reader2/issues/929)), after stage 1's
settings object (`docs/notes/2026-12-31-prereduce-stage-1.md`). The owner, 2026-12-31: "Let's implement everything
you've just said to me, in a methodical fashion", and later the same day: decisions become options, in the data type's
tab or with their experiment.

## What changed
- **One absorber lookup, `absorbers.model_for(energy, setting, absfac, calibrated_foils)`.** It returns the model, or
  1.0 with no absorber in, or (None, reason) for one whose factor is unknown. It replaces four copies:
  `Experiment.absorber_model`, `dose.absorber_factor`, EXAFS's per-point lookup and `gid.frame_scale`. Each caller
  keeps its own error type and its own arithmetic, so the numbers hold to the bit.
- **The dose and the GID maps follow the calibrated-foils preference** as everything else does: `scan_dose`,
  `Experiment.dose` and `GIDParams.calibrated_foils`, the last set from `PreReduction.calibrated_foils`. Before, both
  took the calibrated foils whatever the preference. OUTPUT_DECISIONS has the row.
- **One real/live, `fitcore.fluorescence.real_live`.** `normalise_spectrum` and EXAFS's three copies take it.
- **One place for a frame's factors, `prereduce.frame_factors`:** the divisor, its gain, the absorber model and the
  setting. `_frame_normalised` and GID's background scale take it. Stage 3's region sums and stage 5's kept sums
  build on it.
- **A factor the object gives (`PreReduction(absfac=...)`) reaches the curves and Reflectivity's rows**, as it reached
  the cuts. Stage 6's tracing found that it did not.
- **Dynamics' runs find their GID rows from the mean frame read with the object's flat field.**
- **Stage 6's first version came in with this stage:** `lss_core/chains.py` and `docs/chains.md`. A subagent of this
  session built it; its note is `docs/notes/2026-12-31-pre-reduction-chains-as-data.md`. Its steps now name the
  one lookup and the one real/live.

## Measured (this session; NX at 10 keV)
- **The two factor models per unit:** 1/T = 1.4729 with the calibrated foils, 1.4247 for 50 µm Al.
- **A scan's dose with the preference off over its dose with it on:**

  | Scan | #A | Off / on |
  |---|---|---|
  | 15 | 8 | 1.2553 |
  | 11 | 12 | 1.4259 |
  | 9 | 18 | 1.6997 |
  | 6 | 41 | 3.1477 |

  At the default nothing changes.
- **No number moved at the defaults:** 616 tests of the touched paths pass, the legacy export fixtures among them.
  One more failed when the kernel killed a worker for memory (two suites ran at once) and passed alone.

## Found on the way, for later stages
1. **A saved EXAFS file divided by the counting time still says "I0: the monitor (gain-corrected)"**, and its command
   line names no divisor (stage 6's agent, measured on a synthetic energy scan). For stage 4
   ([#936](https://github.com/Dave-J-W/LSS_Reader2/issues/936)): the Vortex chain and its provenance.
2. **`images.prefetch` computes the exact flat field with the global and throws it away:** time only, no number. For
   stage 5 ([#937](https://github.com/Dave-J-W/LSS_Reader2/issues/937)).
3. **`dead_time` is not consulted yet:** real/live is the one model. Stage 4 reads it.
4. **The GID page's burn in reflectivity geometry still ignores the absorbers badge** (stage 1's note, finding 2). It
   waits for the tabs' pull request, which edits the same lines of `expgui/gid.py`, and then gets its
   OUTPUT_DECISIONS row.
