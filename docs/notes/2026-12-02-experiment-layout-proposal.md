# A layout by experiment type: the owner's request and what the prototype found

- **Date, who:** 2026-12-02, GUI manager (#368; asked by the owner on 2026-12-01: a plan with mockups for a reduction
  workflow per experiment type, in two hierarchies to see and try)
- **Answer:** the plan is `docs/gui/experiment_layout.md`, the prototype `expgui/` (View › Experiment layouts
  (prototype)…), and the screenshots `docs/gui/experiment_layout/screens/`.
- **Found while building it:**
  - **Routing:** the scan identification (`lss_core.series`) is enough to route a real file. On the NX school file
    it sends S# 3 and 6–9 to Reflectivity, S# 11–12 to GID, and the burns S# 14–15 (Det_Th 16.5°) to GID › Dynamics,
    in 9 ms.
  - **Not identified:** GIXOS and diffuse scans; a fluorescence burn is not told apart from a one-level XFNTR series.
  - **Cost of reduce on arrival:** a Ref Patch of S# 6–9 takes 1.1 s the first time and 0.07 s cached; the GID map
    of S# 11–12 takes 2.5 s.
  - **Nothing left behind:** every main tab of today's window has a destination (`expgui/layout.FROM_TABS`).
- **How it is known:**
  - tests `tests/test_ngui_experiments.py`;
  - runs: the timings, through `lss_core.Experiment` on a copy of the NX file with its frames linked;
  - reading: the identification gaps.
- **Numbers that changed:** none (a prototype).
