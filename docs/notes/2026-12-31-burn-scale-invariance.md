# Does a burn's change time depend on the absorbers switch? (2026-12-31)

**The question.** The stage-1 note of the pre-reduction refactor (#929) found that the GID page's burn test kept a
reflectivity-geometry scan's absorbers in while the absorbers badge said out (its finding 2). Making it follow the
badge divides the burn's intensities by T(n). Does that change the burn's verdict, its model and its 5 % change time,
or only its values?

**The answer.**

- It should not: a constant c times every intensity and its error leaves each trend's χ² and its relative change
  alone. This is invariant I58 in `docs/physics_notes.md`.
- Measured on the nine public NX scans the burn test takes in reflectivity geometry (`Experiment.burn(scan)` against
  `burn(scan, absorbers_out=True)`):
  - the values and errors move by one constant per scan, 1/T(n), from 994 (scan 9) to 4.23e8 (scans 4, 5, 10 and 13),
    to 1e-12;
  - on 7 of the 8 scans with counts, the model chosen and the change time agree within 3e-6 relative;
  - on scan 7 (c = 1.46e5) the model flips from exponential to double exponential, and the change time moves from
    2.08 s to 1.42 s.
- The cause is the trend fit, not the absorbers:
  - the double exponential's bounded `curve_fit` stops at its rate bound (k1 = -1/24) at one scale and not at the
    other (χ² 1697.6 against 1730.2);
  - with it at its bound, the overdispersion is taken from the exponential (1717 against 75.2), so the QAICc ranks
    the models differently.
  - The bounded method (`trf`) with its default `x_scale=1` is not scale-invariant when the amplitudes are about 1e5
    and the rates about 1e-2.
- Filed as #944 and pinned by an `xfail(strict=True)` in `tests/test_burn_absorbers.py`. It applies to every burn
  whose scale changes (a divisor, the absorbers, the old GUI's burns too), not only to this change.

**What was measured, what was only read.** The table in #944 was measured on the NX file in this session. The
optimiser's `x_scale` as the cause was read from the code and SciPy's documentation; it was not tested.

**Fixed the same day (#944).** The exponential fits now work on y and σ divided by a power of two near the median of
|y| (`trends._y_rescaled`), so the bounded refinement always sees amplitudes of order one. Scan 7 is the exponential
and 2.08 s at every factor from 1e-3 to 1e9 (card s02, measured); a power of two changes nothing, bit for bit
(`tests/test_trends_scale.py`). The optimiser's `x_scale` named above as the likely cause was not changed: dividing
the data was enough, and it keeps data of order one fitted bit for bit as before.
