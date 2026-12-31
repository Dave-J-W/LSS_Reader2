# 929-gid-burn-absorbers: step cards

<!-- Drawn by cardfile.py (lss_toolbox.trail in LSS_Reader2) from the cards in this folder: edit the cards, not this file. -->

![The cards as a flowchart](flowchart.png)

**Checks:** all passed.

## s01 · Does making the GID page's burn test follow the absorbers badge in reflectivity geometry move only the values, or also the burn's verdict (its model and its 5 % change time)?

*2026-12-31 · perf session · data: real*

- **Smallest real check:** Burn each of the nine NX school scans the burn test takes in reflectivity geometry twice, with its absorbers kept in (what the GID page did) and divided by T(n) (the badge's default), and compare the values, the model chosen and the change time.
- **Found:** The values and errors move by one constant per scan, 1/T(n), from 994 (scan 9) to 4.23e8 (scans 4, 5, 10, 13), to 1e-12 (s01a1). The model and the change time agree within 3e-6 relative on 7 of the 8 scans with counts (s01a2). On scan 7 (x1.46e5) the double exponential's bounded fit stops at its rate bound at one scale and not at the other, so the model flips from exponential to double exponential and the change time moves from 2.08 s to 1.42 s: the trend fit is not scale-invariant, which no absorber question should touch.
- **Decision:** adopt ad49492c; open #944 for the trend fit's scale dependence

![s01a-gid-burn-absorbers.png](figs/s01a-gid-burn-absorbers.png)

The fix: `PreReduction.call_kw('burn')` is the frame keywords (the GID geometry's `absfac`) and `absorbers_out` (the
reflectivity geometry's), and the GID page's Dynamics passes it to `Experiment.burn`. Invariant I58 in
`docs/physics_notes.md` (a burn's change times do not depend on its intensities' scale) holds on scans 8 and 9 in
`tests/test_burn_absorbers.py`, and an `xfail(strict=True)` there pins scan 7 until #944.

Why scan 7: with the double exponential at its bound, the overdispersion is taken from the exponential (1717 against
75.2 from the double exponential at the other scale), and the QAICc then ranks the models the other way. The likely
root, read from the code and not tested: the bounded `curve_fit` uses `trf`, whose default `x_scale=1` is not
scale-invariant when the amplitudes are about 1e5 and the rates about 1e-2.

Figure s01a: s01a1 the ratio of the two runs' intensities per scan (its smallest and largest over the frames
coincide); s01a2 each scan's 5 % change time, absorbers out against kept in, scan 7 off the line. Made by
`make_figs.py` beside this card.

## s02 · Does fitting the exponential trends on y and σ divided by a power of two near the data's size make the burn's model and change time independent of the intensities' scale, as invariant I58 says they should be, and what does it move?

*2026-12-31 · perf session · data: real · after s01*

- **Smallest real check:** Analyse NX scan 7's burn as the burn test does with its intensities and errors times factors from 1e-3 to 1e9, with the fitters before and after; and burn the nine NX reflectivity scans with the absorbers kept in and divided out, before and after.
- **Found:** Before, scan 7's model flips from exponential to double exponential at every factor from 1e4 up, and its change time drops from 2.081 s to 1.425 s (s02a, grey); after, it is exponential and 2.08126 s at every factor (s02a, black). With the absorbers divided out (x1.46e5) it now agrees with the absorbers kept in to 4e-10. On the other NX burns the change times move by at most 5.2e-6 relative, all of it in the double exponentials of scans 5, 10 and 13 (scan 13's with the absorbers out, 0.9282541 -> 0.9282493 s), whose refinement settles at another point within its tolerance; the exponential verdicts move by at most 2.3e-9 and the constant and linear ones not at all. Kept in against divided out, the double exponentials now agree to 1.9e-6 and the exponentials to 1.7e-9. Data of order one (the power of two 1) are fitted bit for bit as before.
- **Decision:** adopt; closes #944

![s02a-trend-scale.png](figs/s02a-trend-scale.png)

The fix is `trends._y_rescaled`, wrapped around the exponential and double exponential fitters like `_rescaled`
for the time axis: y and σ are divided by c = 2^round(log2(median |y|)), the amplitudes and their covariance are
multiplied back by c, and χ² is unchanged. The grid search gave amplitudes by linear least squares, which scale exactly;
only the bounded refinement (`curve_fit`'s trust region with `x_scale` 1) depended on the scale, and it now always sees
amplitudes of order one. A power of two divides exactly in floating point, so a rescaling by one changes nothing at all
(`tests/test_trends_scale.py`).

Why it matters now: since #945 the absorbers badge's default divides a reflectivity burn's intensities by T(n), up to
4.2e8 on NX, which is where the old fit went astray.

Figure s02a: scan 7's 5 % change time against the factor on its intensities and errors, before (grey) and after
(black); the dashed line is its 1/T(n). Made by `make_figs.py s02` beside this card.
