# Outlier pixels in a stack of frames at the same conditions (F40)

- **Date, who:** 2026-11-29, main man (F40 in #150; the owner, 2026-11-28: "make some progress on" the parked
  issues).
- **Answer:**
  - `lss_core.stack.find` leaves out a pixel of a frame when its count is improbable given the pixel's total over
    the stack. Given the total T, a frame's count is binomial with the frame's share, which is exact for Poisson
    counts with a common rate ([two Poisson counts given their sum are binomial](https://en.wikipedia.org/wiki/Poisson_distribution#Sums_of_Poisson-distributed_random_variables)).
    The threshold is α = 10⁻³ / pixels tested (Bonferroni), about 6 σ for five Pilatus 100K frames.
  - A first version estimated the rate from the other frames and lost about 160 pixels per stack at a
    background of 2 counts. Where every other frame read 0, the estimate was 0 and any count looked impossible.
    The binomial test has no rate to estimate.
  - Each frame's share comes from its total counts, so a frame-wide change the monitor missed is not read as
    spikes. A sample that changes locally (a burn) is read as outliers where it changes most.
  - Off by default: `exp.cut(..., summed=True, reject=True)`. The window's Sum is the next step (a GUI task).
- **How it is known:** test `tests/test_stack_outliers.py`; run (2026-11-29):
  - 30 pure Poisson stacks (14 million pixel tests) lose no pixel. Spikes are found from about 6 σ (+30 on a
    background of 2, +200 on a peak of 502), but not +12 on 2 or +60 on 305.
  - NX 14 (21 frames): nothing left out. NX 15 (a burn): one pixel, in the first frame, which fades from 102 to 26
    counts.
  - What a cosmic ray leaves on a Pilatus (a photon-counting detector) is from reading only, not measured.
- **Numbers that changed:** none (off by default); `COMPARISONS` C76.
