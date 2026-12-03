# PILATUS3 frames: camserver's flat field is now applied exactly (#390)

- **Date, who:** 2026-12-03, Detectors session (#390, part of the PILATUS3 package #394)
- **Answer:** camserver stores round(q × c), with c the rate-corrected integer and q the flat field rounded
  to 1/1024. Rounding moves a value by at most half a count, so wherever c < 1/(2 |1 − q|) the stored value is
  c itself: **the flat field is not applied at low counts** (below 34–171 counts for pixels with FF
  0.985–1.013; at every count at the module edge, FF ≈ 0.6). The reader now reads such frames as
  FF × round(stored / q). That recovers c exactly where q ≥ 1, within one count without bias where q < 1, and
  then applies the exact flat field at every count, which also removes the 1/1024 quantisation.
  - It applies where the frame's `# Flat_field` file is in `lss_core/data/pilatus`. Today that is the 200K,
    S/N 2-0325, at 4.5 keV, which also took the NX school frames.
  - Other frames, and camserver's −2 pixels, are as stored.
  - Preference "PILATUS3 flat field: as camserver stored (legacy)" gives the stored values.
- **How it is known:**
  - The pipeline was measured on the owner's PC on 2026-12-02 (`FINDINGS_camserver_pipeline_2026-12-02.md` in
    the owner's Detectors workspace). All 8,560 clamped pixels read round(q × (Count_cutoff − 1)). An
    integer-gap test on 14,920 readings gives 15 misses for this order, against 160–176 for the others.
  - Test `tests/test_pilatus3.py`: synthetic frames made with the measured arithmetic.
  - Run: NX school scans 6–9 with the switch on and off.
- **Numbers that changed** (rule 1):
  - NX school scans 6–9, the default reduction: R is unchanged at Qz 0.018. It is lower by a median 0.080 %
    and at most 0.295 % (Qz 0.43). σ changes by −0.21 % to +0.11 %.
  - These are the high-Qz points that read high as stored. `OUTPUT_DECISIONS` row of 2026-12-03, COMPARISONS
    C98.
  - The legacy export fixtures are made with the legacy switch on and are unchanged.
