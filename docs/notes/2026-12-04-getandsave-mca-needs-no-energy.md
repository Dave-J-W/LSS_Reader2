# getandsave_mca scans need no energy for their absorber factor (#423 closed)

**Date:** 2026-12-04
**How known:** the owner's answer (below); reading only. Nothing was measured.

**Question (#423).** A `getandsave_mca` scan has no `#W`. So the reader doesn't know the energy for its absorber
factor:
- the window keeps the field's 1.4247 per unit (50 µm Al at 10 keV);
- `Experiment.fluorescence` raises and asks for `absfac=`.

The issue asked where the energy should come from: the MCA file's `#Energy`, or the `#W` of the scan whose
`#A` is used.

**Owner, 2026-12-04:** "getandsave_mca is a diagnostic-type scan that does not need attention because we use
it to check basic functionality, not to collect scientific data. Real fluorescence experiments use a different
spec-function that saves more information."

This repeats the owner's answer of 2026-11-17 (`docs/physics_notes.md`, "`getandsave_mca` is a test macro"). The
normal XFNTR scan is `fluo_p` (an `MCAscanpt` hklscan in Qz with a `#V` line, `docs/gui/workflows.md`). #423
should have been checked against that answer before it was opened.

**Decision.** No change. The window keeps 1.4247 for such a scan and says the energy is not known. The script
still asks for `absfac=`. No output number moves, so no `OUTPUT_DECISIONS` row.

**Not decided here.** Whether `fluo_p` scans carry everything the factor needs (`#A`, `#W`) is the separate
check the 2026-11-17 answer asked for, on the next new file.
