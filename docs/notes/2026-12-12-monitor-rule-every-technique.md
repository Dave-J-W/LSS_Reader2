# The monitor rule is for every technique: the owner's direction, and an explainer

- **Date, who:** 2026-12-12, perf session, asked by the owner: "The monitor rule is actually broadly applicable to
  all techniques, not just exafs, if properly generalized. I was overwhelmed by the data and would like a better
  explainer about all that."
- **Answer:** an explainer of 7 pages in LSS_Reader2-private, `studies/monitor_rule/explainer.pdf`.
  - It is drawn with cartoons, with the real numbers kept to small tables.
  - It names no scan, file, edge or date.
- **The rule, in three parts** (as coded in `lss_core/exafs.py`, #559):
  1. **A witness.** A signal proportional to the flux on the sample, normalised like the data. In EXAFS it is the
     elastic scatter in the fluorescence detector, divided by monc.
  2. **Where the witness changes for real.** In EXAFS, the edge (−20 to +50 eV), which is judged by the step test
     only.
  3. **The tests and the levels:**
     - **step:** at a monc drop (5 % or more below a robust Theil–Sen line through 5 neighbours on each side), the
       witness more than 4 σ off its own such line;
     - **drift:** the witness more than 10 % (level 2, the default) or 5 % (level 3) off one robust line through
       its side of the scan;
     - **the bar:** it sets the drift cut by hand.

     On 23 738 points of 180 real energy scans, levels 1, 2 and 3 leave out 42, 271 and 1450 points.

  Only parts 1 and 2 depend on the technique.
- **A witness for each technique (proposed):**

  | Technique | Witness | Where it changes for real |
  |---|---|---|
  | EXAFS | the elastic and Compton in the MCA | the edge |
  | XFNTR | the scatter peak in the MCA | around the critical angle |
  | Single spectra, time series, burns | the scatter peak in the MCA | nowhere |
  | Reflectivity | a background box on the area detector, or monc/monp | absorber and slit changes (segments) |
  | GID, GISAXS | a background box away from rods and peaks | the rods and peaks (masked) |

  - Where monp is recorded, monc/monp is a free second witness for monc's own faults.
  - The reader's P29 check (monc at slit changes, `lss_core/joinchecks.py`) would be folded in.
- **Proposed for the reader** (nothing built yet):
  - move the rule into a module of its own, with the drift judged by segments;
  - a witness per technique;
  - a witness-alone test, for a detector that falls while monc stays level (the sample or the beam moved: the step
    test cannot see it);
  - one monitor-doubt control in every flow;
  - tests: synthetic first, then one private test on real data per technique (rule 16).
- **Waiting for the owner** (the explainer's questions):
  - which techniques first;
  - monc/monp as a second witness everywhere;
  - glitch energies flagged across scans;
  - the default level;
  - whether to file a task issue.
- **How it is known:** reading `lss_core/exafs.py` and the #531 trail's counts (s16, s27, s31–s33). The explainer's
  figures are synthetic cartoons.
