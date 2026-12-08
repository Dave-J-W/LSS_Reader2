# The error default: counting × 1.08 plus 0.135 % of each point, in place of × 1.12 alone

- **Date, who:** 2026-12-08, main man. The owner ruled on #457: "It's not resolved but the new numbers should be
  used by default to replace the 1.12". gidder made the study (C112) and the private figures, which the owner
  saw on this PC.
- **Answer:** real reflectivity points scatter more than their counting errors within a scan, in two ways:
  - by a scale on the counting error, s;
  - by a fixed fraction X of each point, independent from point to point.

  One scale alone can't describe the excess: what the data need rises with the counts, from 1.04 to 1.65. The
  default is now s = 1.08 and X = 0.135 % (`errors.DEFAULT`), X the median of 17 beamtimes. The owner, after
  seeing the figures: "use the median R error for now". The pooled X, 0.10 %, is honest from 1e4 counts up;
  the median errs high above 1e5 counts, by 7–18 %. The issue stays open:
  - X differs between beamtimes, from 0 to 0.47 %;
  - it was measured only from Qz 0.04 Å⁻¹ up, at a signal-to-noise of 5 or more;
  - gross and net weren't separated where the background is large.
- **How it is known:** gidder's run on private data (C112, held out by beamtime; derived numbers only, in the
  `OUTPUT_DECISIONS` row); tests `tests/test_excess_fraction.py` and `tests/test_error_default.py` (NX).
- **Numbers that changed:** reflectivity error bars, × 0.996 median on NX school 6–9 against × 1.12 alone
  (× 0.970 to × 1.40). R moves only through the patch weights, at most 4.39e-4 against legacy. Before and after
  are in the 2026-12-08 `OUTPUT_DECISIONS` row.
