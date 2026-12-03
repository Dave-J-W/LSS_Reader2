# The footprint fraction was wrong, or raised, at negative in-plane angles (#401)

- **Date, who:** 2026-12-03, main man (covering gidder, by the owner's word), doing #401.
- **Answer:** the window's `calArea` corner bookkeeping, copied into `pinhole.area_fraction(s)` and
  `gid.cal_area`, assumes an orientation of the two slit rays that holds only for dth ≥ 0. The footprint is
  symmetric across the beam, so the fraction at −dth is the one at +dth. All three now work it out at |dth|.
- **How it is known:** a fuzz of 200 000 plausible geometries (S1 h 0.2–12 mm, S1 v 0.005–0.3 mm, S4/S5 h
  0.1–8 mm, α 0.0005–0.06 rad, sample–detector 300–1200 mm, slit 50–600 mm from the sample, dth ±0.6 rad)
  against an exact Sutherland–Hodgman clip of the footprint by the two rays' half-planes.
  - At dth ≥ 0 the old code equals the clip to 1e-9 in every case.
  - At dth < 0 it raised "pop index out of range" in 0.3 % (the error of #401, met on a real pinhole series in
    the GUI manager's smoke run).
  - At dth < 0 it gave another fraction in 0.7 % of geometries at |dth| < 0.02 rad, 3.4 % at 0.02–0.06,
    8.8 % at 0.06–0.15 and 20 % beyond. Nearly always the difference was more than 1 %, some 0 for 1.
  - Tests: `tests/test_pinhole_area_symmetry.py` (the clip is the reference there),
    `tests/test_gid_area.py::test_symmetric_in_two_theta`, which was a strict xfail ("2 % at ±20°", ASSESSMENT)
    and passes now.
- **Numbers that changed** (rule 1):
  - only fractions at negative in-plane angles in the geometries above; dth ≥ 0 is bit for bit unchanged;
  - GID patch maps change in the columns at negative offsets of such geometries, and the window's calArea at
    −2θ;
  - OUTPUT_DECISIONS row of 2026-12-03.
