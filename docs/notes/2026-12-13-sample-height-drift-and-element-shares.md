# Does sample-height drift during an EXAFS scan move counts between the detector's elements, and is it rate-dependent too?

- **Date, who:** 2026-12-13, perf session, asked by the owner. The task is #637, which examines it on every real
  EXAFS beamtime with the 7-element detector and with the 4-element one.
- **The owner's concern, in short:**
  - EXAFS scans are the longest series, and the liquid's height drifts between the periodic sh alignment scans.
  - The beam footprint then moves on the sample. That redistributes counts between the detector's elements and
    probably moves their sum.
  - The pattern should be alike within a beamtime, since the detector stays put, and alike across the recent
    beamtimes that used the same placement.
  - Because time passes while the energy is swept, the drift could confound the energy-dependent results, "also
    rate dependent?".
- **Answer:**
  - **The footprint can move far.** It moves along the beam by Δh / tan α
    ([Gibaud, Vignaud & Sinha 1993](https://doi.org/10.1107/S0108767392013126)).
    - At about 2 mrad, below water's critical angle (about 2.2 mrad at 10 keV), a 10 µm fall moves it about 5 mm.
    - That is half the length a 20 µm beam lights.
  - **The monitors can't see it.** Monc and Monp sit upstream of the sample, so only the elements themselves can.
  - **It can be rate-dependent too, in three ways:**
    1. **Time, energy and rate run together.** Along an energy scan, time grows with the energy, and across the edge
       the rate grows too.
    2. **The rates change.** The redistribution changes each element's own rate, and with it the element's dead
       time and its line's centre. Card s24, the trail's card on rate against time, found that the centre follows
       the rate.
    3. **A χ² test makes it look rate-dependent.** A share drifting by a fixed fraction gives a χ² excess that
       grows with the counts.
       - Card s58's element test, the check that each element's share of the line holds along a scan, read
         χ²/dof about 3.2 at the median and 363 to 389 above 0.1 Mcps.
       - At 10 to 100 times the rate, the same per-cent drift would read 20 to 200.
       - So #631, the task on the seven elements disagreeing above 0.1 Mcps, should first measure the drift in per
         cent against the rate.
  - **What it does to the EXAFS.** A sum drifting by ε per eV scales χ(k) like a Debye–Waller change of about
    −1.9 ε Å², since E − E0 = 3.81 k² eV·Å² ([Rehr & Albers 2000](https://doi.org/10.1103/RevModPhys.72.621)).
    For example, 10 % over 600 eV gives −3 × 10⁻⁴ Å².
  - **How to tell the causes apart.** The line and the scatter come from the same footprint, so they are
    distinguished by what each share follows.
    - Geometry moves the line's share and the scatter's share together, in step with the time since the last
      alignment, and both reset at each realignment.
    - A live-time error moves both shares with the element's rate.
    - The line's rate blur moves the line's share alone, with the rate.
    - Self-absorption moves the line's share alone, with the energy.
- **Candidate invariant** (for the table in `docs/physics_notes.md` once a test on real data checks it): for a
  sample and detector that do not move, at one energy and one rate, each element's share of a line and of the
  scatter is the same at any time.
- **How it is known:**
  - reading only: the geometry, the arithmetic, and three cards of the trail of #531, the task on line fits of
    real EXAFS scans. They are s24 and s58 (above) and s39, which found that the elements' shares of the counts
    differ by beamtime;
  - no run on data yet: #637's step 1 is the real first check.
- **Numbers that changed:** none.
