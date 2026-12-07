# NX's two Qz levels' lights differed because scan 12 stopped after 4 frames: one light for the set

- **Date, who:** 2026-12-07, gidder (#500, found by #489).
- **Question:** NX 11 + 12's two levels' light along the beam axis, R(x), differed in shape (R2/R1 0.85–1.14
  across the stretch both light), and the join depended on the stretch they were matched over. Was each
  column's light blurred over the footprint it accepts through S4, which the generator does not draw?
- **Answer: no, the short level.**
  - **The blur:** a column accepts 0.46 mm (level 1) and 0.52 mm (level 2) rms of the beam axis. For NX's 33 mm
    beam that changes R2/R1 by 0.05 % at most.
  - **The short level:** NX's scan 12 (`dth 14 18 40`) stopped after 4 frames, at Det_Th 14.0–14.3°, while the
    #483 study drew 41 frames for both levels. Four frames barely move the columns along the beam axis, so a
    level fitted on its own cannot tell its light from its scattering.
  - **The check:** drawn in NX's layout (`gp.make_set(stopped=gp.NX_STOPPED)`), synthetic sets reproduce NX's
    two lights (R2/R1 rms 0.21–0.27, NX 0.20; the full layout 0.04–0.05). Their join reads +7.8 to +9.7 % high
    under uniform light and +31.4 to +31.8 % under NX's beam, with 0–10 % of sets within 1σ.
- **What changed:** the response 'beam' fits one R(x) on all levels at once, each with its own S(2θ)
  (`pinhole.shared_beam`, `GIDParams.beam_levels` 'shared', the default). 'each' is the behaviour before.
  `gid.BEFORE_500` keeps it for recipes and workbook settings that do not name it.
  - **NX's layout:** the join reads −1.5 to −0.8 %, 37–50 % of sets within 1σ (noise-free −0.8 % and −1.0 %,
    against its stated 1.2 %).
  - **The full layout:** +0.04 to +0.19 %, where it read −0.06 to +0.05 %.
  - **A wrong header:** 5 mm long and left uncalibrated, the join reads +1.61 % (uniform) and +0.94 % (NX's
    beam), against −0.12 % and −0.09 % before. The default calibrates the distance.
- **How it is known:**
  - run `python tests/tools/gid_shared_light_500.py` (`shared_light_500_summary.csv`, `nx_light_500.csv`);
  - the #483 study remade at the new default (`conditions.csv`, `nx.csv`);
  - tests `tests/test_gid_shared_light_500.py`,
    `tests/test_synthetic_gid_pinhole.py::test_a_stopped_scan_writes_its_first_frames_under_its_planned_command`.
- **Numbers that changed:** NX 11 + 12's join at the defaults, 1.2038 ± 0.0151 → 1.1569 ± 0.0146, and with it
  the map where level 2 lies; level 2's frames-agree χ²/dof 1.13 → 2.52. See the `OUTPUT_DECISIONS` row of
  2026-12-07 on #500.
