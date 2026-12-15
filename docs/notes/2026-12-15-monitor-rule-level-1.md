# The monitor rule's default is level 1 for 2.1.8: Monc was right at the first points level 2 left out

- **Date, who:** 2026-12-15, main man, for the 2.1.8 release (#524, the release checklist), from gui man's report on
  #621 (the task that passes the preference to every reduction) that `tests/test_real_monitor_doubt.py`, the rule's
  private test (#601, `lss_core.monitordoubt`), failed on 44 cases on `main`.
- **The question:** level 2, the default since 2026-12-12 ("level 2 as default, with global preference settable"),
  left out more points than the test's caps (1 % of the rod, reflectivity and XFNTR scans' points, 0.5 % of the GID
  scans') on 43 of the 274 private SPEC files on the owner's PC, at 1.2 to 3.8 %. The cloud session that set the caps
  measured 0.04 to 0.3 % on the files it had; these 43, from 2018 to 2023, were not among them.
- **What was measured** (runs on the private files on the owner's PC; derived numbers only):
  - On the 43 files, every extra point is one level 2 leaves out where the detector cannot judge: level 1 leaves out
    none of their 166 989 rod-scan points with the beam on, level 2 leaves out 2368 (2228 Monc/Monp steps).
  - 1756 of those steps are the **first point of a rod scan** (one rod scan in five there: 1756 of 7896). At 1726 of
    them Monc/Monp reads high; Monc stands a median 5.1 % above its neighbours' line, Monp 0.01 %.
  - The window's own Ref Patch, with the frames' background boxes as the witness, leaves out the same first points
    (33 in 37 reflectivity series of 8 of the files): the boxes cannot judge them either.
  - **The overlaps decide.** Where a scan's first point repeats a Qz of the scan before (721 flagged first points with
    two to four overlap points), the first point against the scan's other overlap points reads a median -0.4 %
    (middle half -1.4 to +0.6 %) divided by Monc and +3.7 % (+2.1 to +5.1 %) divided by Monp. On 2779 first points
    level 2 keeps, -0.1 % and +0.2 %. So the beam on S1 was stronger at those points, the sample saw it, and Monc read
    it right: level 2 left out good points. (Figure m1a, private, local only.)
  - GID 2θ scans: 9 files would still exceed 0.5 % (0.57 to 1.88 %) with first points kept, from Monc/Monp steps in
    mid-scan; no witness can judge them yet (#601's open item).
- **The owner's answers** (menus, 2026-12-15): "Level 1 for 2.1.8" (of: keep first points at level 2; level 1; let the
  overlap decide; level 2 as is); for GID, "Level 1 for GID"; and for EXAFS, which had its own level-2 default since
  2026-12-09 (#531), "EXAFS to level 1 too": one default for every technique.
- **What changes:** `monitordoubt.LEVEL` 2 → 1, so the preference `{}`, every reduction of the window and the
  Experiment layout, `exafs.MONC_LEVEL` and scripts that pass `monitor_doubt={}` take level 1. Level 1 leaves out the
  beam-off and empty points, a Monc drop the detector did not follow, and a Monc/Monp step the detector confirms.
  Level 2 stays in Preferences. Recipes written since #621 name their level and remake as made.
- **Still open:** a witness that judges the first point of a scan (the overlap with the scan before, for
  reflectivity) and GID's mid-scan steps, before level 2 is offered as the default again; the test's caps hold at the
  default level, now 1.
- **The private test itself** (`tests/test_real_monitor_doubt.py`) now counts at the default level, keeps its check
  of beam dumps at level 2, and takes only data the reductions reduce (a series whose frames hold no reflection ends
  in an error, #674; an XFNTR scan with an absorber of unknown factor is refused). One file still fails its level-2
  dump check, which it has since it was written (#675, a dump running into beam-off at a scan's end).
- **How it is known:** measured (the runs above, and the private tests at level 1: see the pull request).
