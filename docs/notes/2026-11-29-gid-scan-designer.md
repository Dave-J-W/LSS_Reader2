# Det_Th positions for a patched GID scan, from the pinhole geometry (F32)

- **Date, who:** 2026-11-29, main man (F32 in #150; the owner, 2026-11-28: "make some progress on" the parked
  issues).
- **Answer:**
  - Through the pinhole every usable column sees its own 2θ (F45), so one frame covers a band of 2θ. On NX scan
    11 the band is 2.40° wide at Det_Th 14° and 2.87° at 18°, widening with the footprint window.
  - `lss_core.gid_design.design(template, (lo, hi), looks=L)` steps Det_Th uniformly by the narrowest band over
    the positions used, divided by L. With `ends='full'` every bin of the range is seen at least L times; with
    `ends='inside'` the looks ramp up from 1 at the ends. It gives the SPEC line `ascan dth start finish
    intervals time`.
  - **Looks are not only counts.** The column response is estimated from frames that see the same 2θ with
    different columns, so one look per bin leaves nothing to estimate it from. NX 11's 0.1° steps give about
    24 looks.
  - **Not done:** the vertical side (raised-arm levels for higher Qz, one level per template) and the counting
    time.
- **How it is known:** test `tests/test_gid_design.py`; run (2026-11-29): asked for 24 looks over what NX 11
  covers (2θ 13.309–20.181°, ends 'inside'), the designer gives NX 11's own 41 positions, Det_Th 14.000–18.000° in
  steps of 0.1000°.
- **Numbers that changed:** none (a new tool); `COMPARISONS` C77.
