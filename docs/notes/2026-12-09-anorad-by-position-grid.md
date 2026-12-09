# The Anorad found by its position grid: in one beamtime it is the motor named Sample_H

- **Date, who:** 2026-12-09, main man (the owner's question; corrects the reason in
  `2026-12-09-anorad-flag.md`, not its values)
- **The owner's question:** "I have a feeling that sometimes spec is configured to make using the anorad more
  seamless to us, by effectively rebranding the anorad as sample height, leaving the usual sample height motor
  excluded."
- **The answer: yes, in one of the two beamtimes.**
- **How the stages tell apart:** by the grid their recorded positions fall on. The headers name the motors, but
  a configuration can give the Anorad's job to any name.
  - The EPICS sample-height stage has 10,000 steps per mm. Its `#P` positions never show more than four decimals.
  - The Anorad has 25,600 steps per unit. Its positions show five or six decimals, on multiples of 1/25,600.
  - Each beamtime's height scans (`ascan`/`a2scan sh`) were checked for which motor's start position lies inside
    the scan's range, and that motor's positions for which grid they lie on.
- **Found, for the 18 beamtimes of C112 and C113:**
  - **B095e:** all 460 height scans drive the motor named `Sample_H`. Its positions lie on the Anorad's grid in
    92 of 92 informative values, and never on the EPICS stage's. There, `Sample_H` is the Anorad.
  - **Bbe45:** all 313 height scans drive the motor named `an_Sam_H`, on the Anorad's grid (113 of 113). That is a
    documented spec configuration in which the Anorad keeps its name and takes the height macro's mnemonic.
  - **The other 16:** the height scans drive `Sample_H`, which reads as the EPICS stage.
  - Every saved spec configuration that was read, from 2010 to 2026, names the Anorad `an_Sam_H`. The rename
    in B095e came from a configuration that was not kept.
- **What changes:**
  - **The flag's values don't change.** `anorad` is yes for B095e and Bbe45, as before.
  - **The rule does change:** `anorad` = yes when the motor that the height scans drive reads on the Anorad's
    grid, whatever its name. The earlier note's test, "`an_Sam_H` moved", gave the right pair, but for B095e only
    because a motor of that name also moved there.
  - C131's description of U3 ("`sh` moves `an_Sam_H`") holds for Bbe45 only. B095e belongs in U3 because its
    `Sample_H` is the Anorad.
- **The old archive (2018–2023), being added to C131:** the same test finds one 10 keV reflectivity beamtime whose
  `Sample_H` is the Anorad.
- **How it is known:** a run over every scan header on the owner's PC (a private script), and a reading of the
  spec configurations kept on the owner's PC.
- **Numbers that changed:** none.
