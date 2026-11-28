# The owner's decisions of 2026-11-28 on parked defaults: σ × 1.12, the burn estimator, ORSO sQz

- **Date, who:** 2026-11-28, main man (asked of the owner while unparking #142, #143, #168).
- **Answers:**
  - **σ × 1.12** (#142, #143):
    - First answer: "Wait for the 17a check". The check came back the same day (#204: on 1100 real split tests,
      robust pull SD 1.09 → 0.98, ±2 coverage 92 → 95 %).
    - Then: "Yes, make it the default". Budget errors with the counting part × 1.12 are now what a reduction uses
      with no `errors=`. This lifts D20's condition (legacy until a two-file export), and Legacy stays a choice.
    - On NX the error bars grow by a median 11 % and the values stay put (OUTPUT_DECISIONS, 2026-11-28).
  - **GID burn estimator** (#143): "Report both, with the best one as default". Asked which "best", the owner
    chose separated as the default. It falls back to stretched where no shoulder is kept (#191). Stretched is
    reported beside it.
  - **ORSO sQz** (#168): "From each curve's edge fit" (`fresnel.fit_edge_resolution`). Where that fit is flagged,
    the column is left out with a comment.
- **How it is known:** the owner's answers in the session, 2026-11-28; the 17a numbers are from #204's run.
- **Numbers that changed:** the error default (this note's first item). The burn default and sQz follow in their
  own commits.
