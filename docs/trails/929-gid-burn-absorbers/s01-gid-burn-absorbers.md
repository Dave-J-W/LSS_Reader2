---
after:
date: 2026-12-31
who: perf session
question: Does making the GID page's burn test follow the absorbers badge in reflectivity geometry move only the values, or also the burn's verdict (its model and its 5 % change time)?
baby step: Burn each of the nine NX school scans the burn test takes in reflectivity geometry twice, with its absorbers kept in (what the GID page did) and divided by T(n) (the badge's default), and compare the values, the model chosen and the change time.
data: real
figures: figs/s01a-gid-burn-absorbers.png
found: The values and errors move by one constant per scan, 1/T(n), from 994 (scan 9) to 4.23e8 (scans 4, 5, 10, 13), to 1e-12 (s01a1). The model and the change time agree within 3e-6 relative on 7 of the 8 scans with counts (s01a2). On scan 7 (x1.46e5) the double exponential's bounded fit stops at its rate bound at one scale and not at the other, so the model flips from exponential to double exponential and the change time moves from 2.08 s to 1.42 s: the trend fit is not scale-invariant, which no absorber question should touch.
decision: adopt ad49492c; open #944 for the trend fit's scale dependence
fork: no
---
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
