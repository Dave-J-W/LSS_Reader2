# The detector research of 3 and 9 December, against what the EXAFS work now thinks and does

- **Date, who:** 2026-12-13, perf session, asked by the owner: "Look at that detector research tranche and compare
  against what we are thinking and doing".
- **The research:** two bodies, both public.
  - **The Detectors session's batch of 3 December:**
    - the PILATUS3 package (#394, the umbrella task for the area detector's stored values, masks, saturation and
      errors);
    - the MCA pile-up tool `lss_core/pileup.py` (#409, the task that built it). It measures the pair-resolving
      time τ from the counts above the beam, and `clock_exponent` tells the processor's live-clock model from a
      rate series. #421, the open task to tell each processor's live clock from real data, is its follow-up.
  - **Gidder's literature note of 9 December** on the silicon drift detector's count-rate effects
    (`2026-12-09-sdd-count-rate-effects.md`, from #561, the pull request that added it). It has 34 references
    and 16 tests to run on our data.
- **What we think and do now:**
  - the #531 trail's cards s01–s58 (in LSS_Reader2-private), the step cards of the task on line fits of real
    EXAFS scans;
  - the tasks of #610, the map of the #531 report's final version, which include #637 (sample-height drift);
  - gidder's ladder of per-element line models for the next release (#632);
  - the fit presets (#636);
  - the monitor rule's follow-ups (#622 and #623).

## The literature note's 16 tests, against the trail

| Test (note §8) | Status | Where |
|---|---|---|
| 1 offset or gain | done: an offset (the line, the elastic and the escape move by the same eV) | s17, s34, s35, s53 |
| 2 per element | done | s36, s53 |
| 3 low-energy load | not possible: the files hold no input rate | none |
| 4 low-rate reference | done | s53 |
| 5 width against rate | partly: it grows with rate as in the literature | s36, s53 |
| 6 shape | done: a Gaussian with a low tail and a step (Hypermet-like) | s42–s47 |
| 7 dead time per element | open; the files' factor is ten times below the literature's | #612 |
| 8 where the input rate comes from | open; the files write the all-events count as 0 | #612, #613 |
| 9 pile-up | partly: the high side grows with rate (s36, s56); #409's tool never run | #421, #612 |
| 10 escape at each element's angle | not done | #634 |
| 11 escape shift | done: an offset | s34, s35 |
| 12 escape width | done: 0.78–0.81 of the line's | s35 |
| 13 tails in the parent's area | partly | s29, s35 |
| 14 summing | done: each element calibrated before the sum | s40, s53 |
| 15 second peaking time | not done (a beamline test) | #613 |
| 16 temperature | not done: not logged | #613, #634 |

So seven of the 16 tests were done, three partly and six not. Of those six:
- tests 3 and 8 need an input rate the files lack;
- tests 15 and 16 need the beamline;
- tests 7 and 10 can be done now.

**Where the trail agrees with the literature:**
- The width grows with the rate, by about the same amount.
- The shift is of the offset, not the gain.

**Where the literature has no number:** the trail's escape is about 1.3 times Reed–Ware's fraction where it stands
alone (s29, s35). The note found no comparison of an SDD's escape with Reed–Ware's fraction, only candidate reasons.
Geometry alone would need about 40° of incidence.

**Where they disagree:**
- **The shift at 1 Mcps of one element.** The trail measures about −45 eV (s53). The benchmark tables give at most
  11 eV for an Xspress3, and under 5 eV on a 7-element Xspress3 ([4], [7] of the note).
- **The dead time.** The files' factor gives τ = 5–9 ns per element (s39), against a paralysable 66–82 ns for the
  Xspress3 in the literature.
- **The escape's width.** The codes give the escape the photopeak's width at E − 1.74 keV, about 0.91–0.93 of the
  line's. The trail measures 0.78–0.81.
- **The low tail.** The literature's incomplete-charge tail does not depend on rate. The trail's grows with rate
  (s42, s56), as a low bias from tail pile-up would ([9] of the note).

## The main finding: the dead-time factor may leave most of the dead time out

This is a hypothesis, from reading only.
- **The vendor's formula.** The vendor's dead time is the all-events count times the event width, plus the time in
  reset (the note's [7]; the xspress3 module's
  [HDF5 documentation](https://epics-modules.github.io/xspress3/HDF5/HDF5_File.html)).
- **What the files hold.** The files write the all-events count as 0 at every point (s39). Their factor is ten
  times below the literature's.
- **Two possibilities.** Either the Xspress3X is ten times faster per event than the Xspress3, or the factor leaves
  the event dead time out.
- **The size, if the literature's τ is right** (paralysable, 70 ns), against the factor's own 0.06 %, 0.3 % and
  0.6 % at those rates:
  - about 0.6 % at 0.1 Mcps of one element;
  - 3 % at 0.5 Mcps;
  - 7 % at 1 Mcps;
  - under 0.1 % at the surface scans' rates.
- **What it would touch:**
  - The high-flux scans only, which makes it a difference between the two regimes (#611).
  - The elements' shares at high rate. Elements that count about twice as fast as each other lose different
    fractions (#631, the elements' disagreement above 0.1 Mcps).
  - EXAFS amplitudes, damped by about τ times the line's own rate: about 2 % at 0.3 Mcps of one element. That moves
    coordination numbers by as much (#617, FEFF of known compounds). [15] and [16] of the note found a
    coordination number 13 % low at 132 kcps on another detector, from losses that made the input rate wrong.
  - The release's per-element fit (#632), which inherits whatever the factor misses.
- **Tests on the data already held, no experiment:**
  1. **The pile-up tool.** Run `pileup.measure_tau` per element. It takes one beam energy per call, so use stretches
     of an energy scan a few tens of eV wide, or time series and XFNTR angle scans at one energy. A τ near the
     Xspress3's 93–99 ns ([4]) would say the processor's pulse timing is the literature's.
  2. **The shares.** Fit a missing τ to how the elements' shares move with their own rates (#631), with #637's
     footprint drift taken out.
  3. **The processor's code.** Read the processor's dead-time code, and check whether the all-events count reaches
     it (#612).

## The 3 December batch against the current work

- **PILATUS3:**
  - **In use** in the reductions: the flat field is applied exactly by default, each pixel's error follows
    camserver's arithmetic, saturated points are left out of Ref Patch, and the mask tiers apply.
  - **Not yet in the monitor rule.** The detector's own known faults are exactly the "known bad behavior" the owner
    asked each witness to flag. They are not yet among the rule's detector tests:
    - a full counter reads below Count_cutoff wherever the flat field is under 1;
    - the rate correction has its own error;
    - the module edge.

    #622 (the GID witness) and #623 (the reflectivity witness near the critical edge, where the counts are
    highest) should take them.
- **MCA pile-up:**
  - **Built and tested, never run on real data.** `lss_core/pileup.py` was tested on an event-level synthetic
    truth.
  - **The trail went round it.** The EXAFS trail measured pile-up's signature on its own (s36, s56) without the
    tool, and #612 and #613 asked again what #409 and #421 had already framed.

## What our work has that the literature lacks

- a rate law of each element's energy scale (s53);
- a blur of the scatter peak that differs from the line's (s56);
- an escape whose size does not change with rate (s35).

The note found "no code that models gain, offset or width as a function of rate". The reader's calibrated scale and
the ladder's rate kernel (#632) now do, so only internal checks and FEFF (#617) can validate them.

## Records

- **How it is known:**
  - reading only: the notes, the cards' headers, `lss_core/pileup.py`'s docstring and the tasks;
  - arithmetic on their numbers;
  - the processor's dead-time formula's form, from the module's documentation found by a web search (not its
    code).
- **What changed on the tasks (2026-12-13):**
  - comments on #612, #421, #631, #634, #613, #622 and #623;
  - #421 added to #610's map.
- **Numbers that changed:** none.
