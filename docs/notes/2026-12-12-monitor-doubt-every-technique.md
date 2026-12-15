# The monitor rule for every technique: what Monc/Monp and the detector each see, measured

- **Date, who:** 2026-12-12, perf session, for the owner's direction (#601): "execute the monitor rule plan.
  preferably both monc/monp and detector witness each have their known bad behavior that flags points. hardware
  changes have to be accounted for (mostly slits) for monc/monp."
- **Answer:** `lss_core.monitordoubt`, wired into EXAFS (on by default, as since #559), fluorescence (XFNTR, single
  spectra), reflectivity (the joint patch), GID and burns (`monitor_doubt=`, the preference). Each witness flags its
  own known faults; the module docstring and `docs/SCRIPTING.md` ("The monitor rule for every technique") list them.
- **What was measured** (the owner's private files at hand in the cloud session; derived numbers only):
  - **Monp is steady.** Its local scatter is 0.02 to 0.1 % in every kind of scan. Monc's is 0.01 % in GID 2θ scans, 0.1
    to 0.8 % in rod and XFNTR scans, and up to 1.7 % in 1 s sample-height scans: the flux through S1 varies, and Monc
    downstream of S1 reads it (as the 2026-11-16 entry of `docs/physics_notes.md` found).
  - **Monc/Monp follows the deflector** smoothly along a rod or XFNTR scan (up to 40 % over a scan); a Theil-Sen line
    leaves 0.5 to 2 % typically, 3 to 4 % on the most curved scans.
  - **A Monc/Monp step is not proof of a Monc fault.** At a reflectivity point near the critical edge Monc dipped
    8.3 % while Monp held to 0.07 %. Fitted at the edge (`fresnel.fit_edge_resolution`), the point stands -4.7 sigma
    off divided by Monc and -44.5 sigma divided by Monp: the beam dipped on S1, and Monc read it right. So the
    detector decides where it can (it confirms or vetoes). There the background boxes are too noisy and the curve
    changes too fast to decide, and level 2 leaves the point out: the cost of being exclusive. Level 1 keeps it.
  - **Known Monc faults seen in Monc/Monp:** isolated dips of 5 to 8 % with Monp level (rod scans); stretches of 4 or 5
    points where Monc sags 5 to 12 % (XFNTR); the first point of many 1 s sample-height scans 5 to 9 % low (Monc's
    amplifier settling as the beam comes on); and a dump mid-count, where Monp fell 81 % and Monc/Monp read 10 % high
    (Monc's amplifier lags; the detector's gate is not the scaler's).
  - **A repeated feature:** in five repeats of one XFNTR scan, Monc/Monp rises 2 to 3 % at the same angle. An optics
    feature, which the sample likely sees too; below the 3 % cut, so kept. The glitch test flags only beam (Monp)
    changes repeated at one position, a monochromator's glitches.
  - **Level 2 on Monc/Monp alone:** 2 of 2162 rod-scan points (the two dips), 1 of 6384 GID 2θ-scan points (a beam
    change of 26 %), 17 of 5148 XFNTR points (16 ratio steps, the dump), and nothing on the public NX file but the
    beam-off points of its first scans.
  - **Where a detector witness exists** (the elastic in XFNTR spectra, the background boxes of reflectivity frames), it
    rarely decides: near the critical angle the signal changes for real (those points are judged by the step test
    only, `monitordoubt.real_change`), and below it the counts are few.
- **EXAFS, every energy scan on the owner's PC** (438 scans, 58 135 points, 385 with Monp; the PC runner, the
  private test `test_the_monitor_rule_over_every_real_energy_scan`): the new tests add 20 points at level 1 (14 empty
  spectra with the beam on, 6 Monc misreadings both witnesses agree on), 177 at level 2 (0.3 % of the points) and 1438
  at level 3. Two first versions were wrong and were fixed by these runs: the detector's veto asked too much (a 4.1 %
  Monc/Monp step the elastic did not follow, 0.2 % against its 1.2 % scatter, was left out undecided), and the beam
  test took a level that steps between points (the undulator's gap) for a change within one.
- **A finding about #559's drift test** on the same scans: it leaves out 11 748 of the 58 135 points at level 2 (20 %),
  against 271 of 23 738 (1.1 %) on the 180 scans of its study. Which scans, and why, is its own task.
- **Hardware.** Slit blades S0-S4, the Monc gain and the absorbers break the lines into segments between scans;
  alignment scans of beam-path motors (In_Ht, Chi, Phi, Two_Theta, the mirrors, the energy, the slits) are not judged:
  their Monc/Monp moves by up to a factor of 250 by design.
- **How it is known:** runs on the private files in the cloud session (measured), `tests/test_monitordoubt.py`
  (synthetic: 200 replicates, no false flag at level 2, all 600 misreadings of 8 % caught, 18 of 600 dips on S1 lost),
  `tests/test_real_monitor_doubt.py` (private). EXAFS: `tests/test_real_exafs_monc.py` on the PC runner.
- **Still open:** a detector witness for GID (a background region of the frames); a better witness for reflectivity
  near the critical edge (the edge fit itself decided the one case above); the window's control and its passing of
  the preference (#601).
