---
after: s01
date: 2026-12-31
who: perf session
question: Does fitting the exponential trends on y and σ divided by a power of two near the data's size make the burn's model and change time independent of the intensities' scale, as invariant I58 says they should be, and what does it move?
baby step: Analyse NX scan 7's burn as the burn test does with its intensities and errors times factors from 1e-3 to 1e9, with the fitters before and after; and burn the nine NX reflectivity scans with the absorbers kept in and divided out, before and after.
data: real
figures: figs/s02a-trend-scale.png
found: Before, scan 7's model flips from exponential to double exponential at every factor from 1e4 up, and its change time drops from 2.081 s to 1.425 s (s02a, grey); after, it is exponential and 2.08126 s at every factor (s02a, black). With the absorbers divided out (x1.46e5) it now agrees with the absorbers kept in to 4e-10. On the other NX burns the change times move by at most 5.2e-6 relative, all of it in the double exponentials of scans 5, 10 and 13 (scan 13's with the absorbers out, 0.9282541 -> 0.9282493 s), whose refinement settles at another point within its tolerance; the exponential verdicts move by at most 2.3e-9 and the constant and linear ones not at all. Kept in against divided out, the double exponentials now agree to 1.9e-6 and the exponentials to 1.7e-9. Data of order one (the power of two 1) are fitted bit for bit as before.
decision: adopt; closes #944
fork: no
---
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
