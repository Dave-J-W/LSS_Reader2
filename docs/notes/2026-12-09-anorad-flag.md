# The Anorad flag per beamtime: "yes" where the stage moved, 2 of 18, exactly C131's U3

- **Date, who:** 2026-12-09, main man (asked by the owner; #457, the addendum's A10)
- **The question:** the XModJointFit side asked for one fact per private beamtime: was the Anorad stage in use?
  It would turn C131's setup U3, the beamtimes whose height scans drive `an_Sam_H`, from a guess into a label. The
  same flag marks the beamtimes whose beam is steered by a mirror of the harmonic-rejection pair (#536).
- **The owner's answer:** "If anorad moved then that's what we want to know, fill out the column with that value."
- **What was done:**
  - Every scan header of every SPEC file of the 18 beamtimes of C112 and C113 was read.
  - `anorad` is yes where the position of `an_Sam_H`, the stage's motor, differs by more than 0.001 between
    scans, and no where it never changes.
  - The table, with each row's evidence, is in LSS_Reader2-private (`studies/beamtime-configurations/`).
- **Found:**
  - 2 of 18 beamtimes are yes: B095e (cycle 2026-2) and Bbe45 (2026-3). They are C131's two U3 beamtimes.
  - In the other 16, `an_Sam_H` is listed and stays at one position in every scan.
  - So the flag agrees with U3 beamtime by beamtime. C131's tests by U3 (the faint-point scale lower there, p 0.021
    pooled, 0.100 within cycles, chosen after looking) are already the tests by `anorad`, and nothing needs to be
    rerun for them.
  - Two beamtimes are few. U3's X per beamtime is 0.106 and 0.175 % (C131), inside U1's spread.
- **Not answered:** which mirror steered the beam on those two. The headers don't say, and only the owner could.
- **#457 stays parked** (owner, 2026-12-08). This answers A10 only.
- **How it is known:** a run over the SPEC headers on the owner's PC (a private script). The labels are the
  studies' anonymous beamtime hashes.
- **Numbers that changed:** none.
