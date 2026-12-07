# Pinhole GID geometry: fifteen figures

Made by `python tests/tools/pinhole_figures.py [--out DIR] [--only N …]`
(default: this folder). Each figure carries its explanations as labels on
the drawing; the two lines under it say what it shows and which functions
of `lss_core.pinhole` its numbers come from. This file says, for a reader
who is not a specialist, what to look at in each figure and why it
matters.

## The set-up in one paragraph

In grazing-incidence diffraction (GID) the X-ray beam skims the liquid
surface at a tiny angle α (0.09° here), so it lights a long, thin strip
of the surface: the **footprint**, 63.3 mm long and 2 mm wide on the NX
data. The detector sits on an arm, 551 mm from the sample, turned by
Det_Th. In front of it are two slits. **S4**, 271 mm before the detector,
is very narrow (0.2 mm) and acts as a **pinhole**: each detector column can
only see the footprint through it, so each column looks at its own point
of the footprint and at its own angle 2θ. **S5**, 32 mm before the
detector, is wide (3 mm on one side, 14 mm on the other) and decides
which columns can receive light at all. The figures show where these
rules put the light, how exactly the reader computes each pixel's angles,
and what the finite width of S4 changes.

**The reader's usable columns** (`usable_columns`, `frame_columns`; since
the P39 fix, 2026-11-19, D51) are those that S5 passes and that see the
footprint through the whole S4 opening (the inner edges of `s4_window`),
the same on every row. On raised-arm frames (β0 > 1°) the high edge stays
at IDL's because of a stray-light streak (P40b). IDL's own window
(PD_PIN_RANGE: the right width, but centred on the direct-beam column c0)
is kept as the option `footprint='idl'` and drawn in the figures as such.

## Conventions

- **Numbers.** Every point, length and angle is computed by the reader's
  own code (`lss_core.pinhole`), never typed. Frame parameters (Det_Th,
  β0, α, c0 = 47, r0 = 53, D_s = 551 mm, D_p = 271 mm, g_l3 = 556 mm,
  slits S1, S4, S5) come from the public NX school SPEC file
  `sample_data/NX_school/2026sep/20260923` via
  `tests/tools/pinhole_frames.py`; the module size (487 × 195) from the
  image. The one typed constant is the 200K's 17-pixel gap between its two
  modules (DECTRIS 487 × 407 layout).
- **Scale.** 3D panels are orthographic isometric views (elevation
  35.264°, azimuth −45°: the beam runs left to right) at true scale on all
  three axes; close-ups are the same view zoomed, their magnification
  printed in the panel title. **Plan views** (cases 3 and 8) are drawn in
  true millimetres on both axes, but the axis across the arm is stretched
  so that the narrow fan of rays can be seen; the stretch is measured from
  the finished axes and printed in the title ("across the arm drawn ×5").
  Straight lines stay straight under that stretch.
- **Colours**, the same in every figure: vermilion the incident beam
  (k_in); light and dark orange the footprint and the part the usable
  columns see; black rays; blue the arm, its unit vector n and distances;
  green the detector's e_h, e_v and the direct-beam row and column; magenta
  pixel offsets (wx, wy) and IMG_COO_CONV's u, v, w; **purple S5**: its
  blades, the rays through its edges (dashed) and the stretch of the beam
  axis it lets through; grey the lab axes, the per-axis approximations
  and IDL's footprint window (dashed). A purple × marks where S5 stops a ray. Labels are in the colour
  of what they label; a vector's label lies along it, except labels of one
  or two characters (n, x, wy …), which stay upright.
- **What the script adds**: drawing offsets, arcs between two directions
  the reader returned, the point where a ray crosses the S5 plane, clipping
  of close-ups and the outline (convex hull) of a bundle of rays. Nothing
  that changes a number. It also checks that no label overlaps another or
  leaves the figure, and prints any that do (none at present).
- **S5's sides.** The header's S5L opens towards low columns and S5R
  towards high ones (`s5_window`); S4L and S4R are taken the same way.
  On the NX data S4L = S4R = 0.1 mm, so S4's side convention does not
  matter there.

## The order of the figures

From the frame of reference to the effects: what the coordinates are (1);
where the old one-angle-per-row/column formulas are right (2); the one
physical fact that makes them wrong, the pinhole (3); its consequence for
β (4); the extra consequence when the arm is raised (5); why it matters
for the planned second module (6); what makes a column usable (7); and
what the finite width of the S4 "pinhole" does (8). Then the one number
of the geometry the reader measures itself, the S4–detector distance:
what it changes and how single frames calibrate it (9); the light the
beam puts on the footprint point each column sees (10); and how that
light, when the beam is narrow, biases the calibration unless it is
divided out (11, #483). Then the response "beam", from start to finish:
where the light on the footprint comes from and on which column each
point of it lands (12); the model the reader fits, counts = W × S(2θ) ×
R(x), and why a Det_Th scan can tell the scattering S from the light R
(13); the fit itself, and why every Qz level shares one light (14, #500);
and the checks, on NX and on a synthetic set with a known light (15). Q vectors are not a
case: `lss_core.gid.products` computes Q from (2θ, β, α) by the standard
formula; the errors were all in the angles.

## The figures

### Case 1 — Lab frame, arm and the detector's coordinates
`case1_lab_frame_and_detector.png` · NX scan 11, Det_Th 16°, β0 = 0.09°.

**Look at:** (a) the whole set-up at true scale. The beam (k_in) lights the
footprint; one ray goes from footprint point F through the S4 pinhole to
pixel P (row 300, column 100, the last usable column) and arrives at
2θ = 17.927°, β = 4.749°. D = 551.0 mm is the sample-to-detector distance,
D_p = 271 mm the S4-to-detector distance. The two black rays from the
footprint's ends show its reach: the upstream end would land on column
2.7 but S5 stops it (purple ×); the downstream end lands on column 102.0.
(b) The detector close up: the arm's direction n, the detector's own axes
e_h and e_v, and P's offsets from the direct-beam pixel, wx = −9.12 mm and
wy = 42.48 mm.

**Why it matters:** every later figure uses these names. wx is negative
for a column above c0 because e_h points towards *lower* 2θ, a sign that
is easy to get wrong.

### Case 2 — Per-axis angles: exact on the direct-beam column, on the row only with the arm level
`case2_direct_beam_row_and_column.png` · same frame.

The reader used to give each column one 2θ and each row one β (the
"per-axis" formulas `column_two_theta`, `row_beta`); the cuts and the image
axes still do (P38).

**Look at:** (a) pixel A on the direct-beam row and pixel B on the
direct-beam column, with their angles drawn as arcs from the ray's own
direction. On B the two methods agree exactly (β 6.2727°); on A almost
(β 0.0957° exact, 0.0906° per-axis), because the arm is nearly level here.
The note in (a) gives the raised arm (scan 12, β0 = 6.5°): there the
direct-beam row is off by up to 1.02° in β (0.34° inside the usable
columns). (b) The β error over the whole module: zero only on the green
cross (row r0 and column c0), up to −1.06° in the far corner; the dark
blue bar at the bottom marks the usable columns.

**Why it matters:** the old formulas are right only on a cross through
the direct beam; everywhere else each column sees a different footprint
point (cases 3, 4), so the reader now uses the exact transform
(`pixel_angles`, Mati Meron's IMG_COO_CONV).

### Case 3 — The pinhole seen from above: every column sees its own footprint point
`case3_pinhole_top_view.png` · same frame, rays to the direct-beam row.

**Look at:** (a) the fan of rays at true scale: they all pass through one
point, S4. (b) The same from above (across the arm drawn ×5). The black
rays from the footprint's ends reach columns 2.7 and 102.0: that is the
footprint window. S5's two blades (purple) let through columns 27.2 to
139.3; traced back through S4 (dashed purple), they allow the stretch
x = −13.3…49.4 mm of the beam axis (purple line on the beam axis), which
starts inside the footprint and runs 18 mm beyond its downstream end. So
the footprint limits the high side and S5 the low side: the column
reached by the footprint's upstream end (2.7) is stopped by S5. The usable
columns, 28 to 100 (pale blue), end just inside the footprint's reach,
where S4's width starts to cut the light (case 8); they see
x = −12.8…30.6 mm of the footprint (dark orange). The dashed grey rays are
IDL's footprint window (`footprint_window`, after PD_PIN_RANGE, now an
option): the same width but centred on c0, from −2.6 to 96.6.

**Why it matters:** this is the physical reason why β depends on the
column (case 4), and it shows directly how far the footprint and the S5
allowance reach.

### Case 4 — Why β depends on the column
`case4_beta_depends_on_column.png` · same frame.

**Look at:** (a) two pixels on the top row (486), at the ends of the
usable columns (28 and 100). Through S4 they see different footprint
points, F1 at x = −12.8 mm and F2 at x = 30.6 mm. (b) Close to S4 (×25)
their rays cross the slit 2.90 mm apart in height, because their sources
are at different distances. (c) So they leave the surface at different
exit angles, β = 7.620° and 8.217° (0.597° apart), while the per-axis
formula gives the whole row one β, 7.788°: off by up to 0.43° inside the
usable columns.

**Why it matters:** a feature at a fixed β (a Bragg rod's intensity
profile, say) lies on a tilted line across the detector, not along a
row; binning by row smears it.

### Case 5 — Raised arm: the (u, v, w) decomposition, and 2θ depends on the row
`case5_raised_arm_uvw.png` · NX scan 12 (high-Qz level), β0 = 6.50°,
Det_Th 14°; D = 554.6 mm (raising the arm adds 3.6 mm).

**Look at:** (a) how IMG_COO_CONV splits the ray from the slit point S to
pixel P (row 486, column 90): u = −7.40 mm across the arm, v = 264.74 mm
along it, w = 70.37 mm up; then 2θ = Det_Th − atan2(u, v) = 15.600° and
β = atan2(w, √(u² + v²)) = 14.879°. (b) With the arm raised, the
detector's vertical axis leans back, so the top and bottom of one column
are at different 2θ: exact minus per-axis spans 0.029° along column 90,
0.108° along the edge column 194 (which gets no light), against 0.0015°
for that column with the arm level.

**Why it matters:** at the high-Qz level 2θ is no longer a function of
the column alone; the exact transform gives each pixel its own 2θ.

### Case 6 — Where the 200K's second module would be
`case6_second_module.png` · scan 12, Det_Th 14°.

The 200K is two 487 × 195 modules with a 17-pixel gap; the unused one
would sit at columns −212…−18 or 212…406 of this module's numbering.

**Look at:** (a) rays to the modules' end columns: through S4 they look
at beam-axis points far outside the ±31.7 mm footprint (x = −58 to
−559 mm on the low side, 87 to 140 mm on the high side), and S5 stops
every one of them (purple ×). (b) The three modules coloured by the
per-axis β error: up to 7.1° on the low-side module, 4.0° on the high-side
one, 2.2° on the module in use. (c, d) The β and 2θ errors along the top
and bottom rows; the purple bar is what S5 lets through.

**Why it matters:** using the second module needs both the exact angles
and different slit settings: with the present slits it gets no light.

### Case 7 — The footprint at the usual GID angle, and what makes a column usable
`case7_footprint_and_usable_columns.png` · scan 11, Det_Th 16°,
α = 0.0905°, S1 0.10 × 2.0 mm. Added 2026-11-19 at the owner's request
("I don't know what makes [a column] usable, the slit size or the
footprint").

**Look at:** (a) the footprint on the sample at true scale along the beam
(63.3 × 2.0 mm), the part the usable columns see (−12.8…30.6 mm), and,
below it in purple, the stretch S5 lets through (−13.3…49.4 mm): compare
their lengths directly. The small black bar is what one column sees
through S4 and its own pixel width: 2.1 mm. Columns of the second module
would look far off to either side. (b) The same on the column axis: a
column is usable when S5 passes it (27.2…139.3) **and** it sees the
footprint (2.7…102.0); here the low edge is set by S5, the high edge by
the footprint. The footprint window's edges are not sharp: through the
0.2 mm S4 each is a ramp (1.7…3.8 and 100.8…103.3; case 8), so the reader
stops at the ramp's inner edge, 100.8: usable columns 28–100, all fully
lit. IDL's window (hatched, now an option) is centred on c0 and ends 4.2
columns earlier (96.6), so it leaves out columns 97–100 (counts lost, no
bias; P39, fixed 2026-11-19). (c) Footprint length
against α for three S1 heights. (d) The columns that see the footprint
against α: they reach the second module (column 212) only below
α ≈ 0.037°, and S5 would still have to be opened.

**Why it matters:** it answers the owner's question: S5 (the slit size)
sets one edge, the footprint the other.

### Case 8 — What the finite S4 opening does
`case8_s4_opening.png` · scan 11, Det_Th 16°, row r0. Added 2026-11-19 at
the owner's request ("what effect S4 is having").

The reader treats S4 as a line through the centre of its opening (the
"pinhole"). On the NX data S4 is a 0.2 mm gap (S4L 0.1 + S4R 0.1 mm), a
little wider than a pixel (0.172 mm).

**Look at:**
- (a) Plan view (across the arm drawn ×5). Each column accepts a thin
  **bundle** of rays: from anywhere across its pixel, through anywhere in
  the gap. Behind S4 the bundle spreads again and meets the beam axis over
  a stretch: column c0 sees x = −1.1…1.1 mm of the footprint, column 28
  sees −13.9…−11.7 mm, and column 102, at the footprint's end, sees
  30.7…32.5 mm, of which only 52 % is lit. The inset shows the bundles
  narrowing to the 0.2 mm gap.
- (b) The spread of 2θ one column accepts. With the NX S4 it is 0.079°
  wide (2.2 columns; a triangle-like shape, since the gap and the pixel
  are about the same width), while the reader gives the column one angle
  and bins one column (0.036°) wide. S4 alone accounts for 0.042°
  (1.16 columns), the pixel for 0.036°. A 0.1 mm S4 would give 0.058°,
  0.4 mm 0.121°.
- (c) How much of each column near the footprint's downstream end is lit.
  With S4 as a line (pale, "pixel only") the edge is a step one pixel
  wide at column 102.0; through the real 0.2 mm S4 it is a ramp from
  100.8 to 103.3 (±1.2 columns; the low edge, ±1.1 columns, is hidden
  behind S5 anyway). With 1 mm it would spread over ±6 columns.
- (d) A wider or narrower S4, in columns (full widths): a column's 2θ
  acceptance, the footprint-edge ramp, and the ramp S4 puts on S5's edges.
  The last is tiny (±0.08 columns at 0.2 mm): seen from the detector, S5
  is close and S4 far, so S4's width hardly blurs S5's shadow.
- (e) The counts a column collects grow in proportion to the opening:
  ×5 at 1 mm, ×0.1 at 0.02 mm.

**The numbers** (NX, Det_Th 16°; at Det_Th 14° and 18° and on scan 12 the
2θ widths and ramps differ by less than 0.02 columns, while the stretch of
footprint a column sees grows as Det_Th falls: 2.4 mm at 14°, 1.9 mm at
18°):

| S4 opening (mm) | 0.05 | 0.1 | 0.2 (NX) | 0.4 | 1.0 |
|---|---|---|---|---|---|
| a column's 2θ acceptance, full width | 0.047° (1.29 col) | 0.058° (1.58) | 0.079° (2.16) | 0.121° (3.33) | 0.248° (6.81) |
| of which S4 | 0.011° | 0.021° | 0.042° | 0.085° | 0.211° |
| footprint seen by one column (mm) | 1.0 | 1.4 | 2.1 | 3.6 | 8.0 |
| footprint-edge ramp, high / low edge (columns) | ±0.30 / ±0.27 | ±0.61 / ±0.54 | ±1.21 / ±1.09 | ±2.43 / ±2.18 | ±6.06 / ±5.44 |
| S5-edge ramp (columns) | ±0.02 | ±0.04 | ±0.08 | ±0.16 | ±0.39 |
| counts per column (× NX) | 0.25 | 0.5 | 1 | 2 | 5 |

**Why it matters:**
- **Resolution.** The true 2θ resolution of the pinhole map is set by
  S4 and the pixel together, 0.079° full width at NX settings, about
  twice the bin step. Neighbouring bins therefore share resolution (not
  counts); a peak narrower than that cannot be resolved by narrowing the
  bins.
- **Edges.** With the NX settings every usable column is fully lit: the
  reader stops at `s4_window`'s inner edge (100.8, last column 100; dashed
  blue in (c)), and S5's edge at 27.2 is far inside the footprint. Going
  on to the exact footprint edge (102.0) would add columns that are only
  partly lit (column 102: 52 %), which the footprint weight would not
  know. IDL's window (dashed grey, an option) ends earlier, at 96.6.
- **Trade-off.** A wider S4 gives proportionally more counts per column
  and coarser 2θ; below about the pixel width (0.17 mm) narrowing S4 loses
  counts faster than it gains resolution, since the pixel then dominates.
- **Who limits what.** S5 decides which columns receive light (its
  shadow edges are sharp to ±0.08 columns); the footprint decides which
  columns see sample (edges ±1.2 columns); S4 decides how much light and
  how wide a 2θ range each column gets.

Functions: `column_acceptance` (the bundle: `ray_geometry` through
evenly spread points of the pixel and of the opening; `.lit_fraction`,
`.throughput`), `s4_window` (the ramps), `footprint_columns` (the exact
footprint window), `s5_window(slit_offset=…)`; `ray_geometry` takes a
`slit_offset` for a ray through any point of the opening. These were added
for this figure and change no existing result (`pixel_angles`,
`footprint_window`, `usable_columns`, `ray_geometry` bit-identical over
3000 random geometries; tests in `tests/test_pinhole.py` check them
against plain in-plane trigonometry).

### Case 9 — The S4–detector distance, and its calibration from single frames
`case9_distance_and_calibration.png` · NX scan 11, its first Qz level.

**Look at:** (a) through the pinhole a column's 2θ is Det_Th + atan((c − c0)·p / D_p): its distance from the
direct-beam column c0 over the S4–detector distance D_p. A wrong D_p stretches every column's angle about c0
in proportion: at 265.9 mm instead of the header's 271, column 100 reads 37 m° higher and column 28 13 m° lower.
(b) One frame's peak: one point per column (its counts over rows 43–159), fitted with a Gaussian on a line,
centre 16.6331 ± 0.0049°. (c) The same peak in all 16 frames that hold it. Each Det_Th step puts the peak on
other columns. At the header the centres drift by +0.0171° per degree of Det_Th, χ²/dof 3.69; at the
calibrated 265.9 mm the drift is +0.0002 and χ²/dof 1.41; as far the other way, −0.0183. (d) The calibration:
χ²/dof of the frames' centres about their mean, for every distance from 0.90 to 1.06 × the header in 1 mm
steps. The result is the vertex of a parabola through the minimum, 265.9 ± 1.2 mm. The ± is where χ², scaled
to 1 per dof at the minimum, rises by 1.

**Why it matters:** the distance is the one geometry number that is not simply read from the header. A wrong
one moves peaks by tens of m° at the detector's edges, and it smears a peak in the patched map, since every
frame puts it somewhere else. The drift is a known fraction: about 1 − D_true / D_assumed degrees per degree.
The calibration is "reliable" only if χ²/dof ≤ 25, |drift| ≤ 0.01 °/°, the vertex is inside the range tried
and the error is under 5 mm (`calibrate_distance`); since #483 the reader calibrates each set this way by
default (`gid.set_distance`, the first Qz level that calibrates reliably).

Functions: `pixel_angles`, `frame_columns`, `single_frame_peaks` (the figure refits (b) as it does, and refuses
to draw if the centre differs), `frames_agree`, `calibrate_distance`; `gid.calibrate_level`.

### Case 10 — Each column sees its own point of the footprint, and the light there
`case10_light_on_the_footprint.png` · NX scan 11.

**Look at:** (a) where on the beam axis each column looks through S4 (`source_positions`): a different point
for every column, and the mapping turns with Det_Th (14°, 16°, 18°). (b) The light along the footprint, from the
data: the response "beam" fits one profile R(x) on the beam axis, shared by all frames (1 mm bins, mean 1 over
the lit bins). The response "physical" models a Gaussian beam: 64 µm high at α 0.0905° is 41 mm FWHM along the
footprint. (c) The light every frame × column receives (`level_light`: R(x) at each column's point). It follows
the point, so it slides across the columns as Det_Th changes. (d) Across one peak's columns (the single-frame fit
window), the light rises, falls or peaks, depending on the frame: from 1.12 to 0.60 at Det_Th 15.4°, from 0.69
to 1.38 at 16.9°.

**Why it matters:** no factor per column can describe light that moves across the columns ("fit" averages it
over the frames); one profile in x can ("beam", the default since #483). And a single-frame fit of a peak sees
the light's slope across it, which case 11 shows.

Functions: `source_positions` (`ray_geometry`'s source point at the direct-beam row), `level_map(response=
'beam'/'physical')`, `level_light`, `frame_columns`.

### Case 11 — A narrow beam's light pulls each frame's peak; the frames then agree at a wrong distance
`case11_beam_light_biases_the_calibration.png` · synthetic (`tests/synthetic/gid_pinhole.py`): NX 11's layout,
one level of 41 frames drawn at 271 mm, a rod at 15.45°, the beam `NX_BEAM` (centre 5.7 mm, FWHM 40 mm along
the beam). The generator puts the light on each column's point from its own flat geometry
(`beam_axis_points`), not from the reader's mapping.

**Look at:** (a) the frame whose peak the light pulls most (Det_Th 14.3°, expected counts). As recorded, its
centre sits −0.0097° from the truth; divided by the light, +0.0008°. (b) Every frame at the true distance. With
uniform light the centres do not drift; under the beam they drift by +11.06 m° per degree, as a wrong distance
would make them; divided by the light, −0.30. (c) The calibration on Poisson frames, the header right. Uniform
light gives 271.1 ± 0.3 mm; the beam as recorded gives 267.7 ± 0.3 mm, about 3 mm short and confidently wrong;
divided by the light (what the reader does since #483, `gid.calibrate_level`), 270.8 ± 0.4 mm. (d) Each
frame's pull follows the slope of ln(light) across the rod's columns.

**Why it matters:** the calibration's error counts only the frames' scatter, so a bias that drifts smoothly with
Det_Th passes every reliability check. Dividing the light out, as the level's own response "beam" finds it, is
what makes the calibration safe under a narrow beam; with uniform light it changes nothing. On NX 11 + 12 it moves
the calibrated distance by 0.1 mm only (265.8 → 265.9 mm), so NX's short distance is not this bias.

Functions: `single_frame_peaks(light=)`, `calibrate_distance(light=)`, `level_light`; `gid.calibrate_level`.
The study behind it: `docs/studies/gid_defaults_483/summary.md` (C125).

Cases 12 to 15 explain the response "beam" from start to finish (`tests/tools/pinhole_figures_beam.py`). Their NX
set is NX 11 + 12 as the window patches it: at its calibrated distance, on the shared 2θ grid, with the one light
`gid.pinhole_patch` finds; the script refuses to draw if its light differs from the patch's.

### Case 12 — Where the light on the footprint comes from, and where it lands
`case12_where_the_light_comes_from.png` · NX scan 11.

**Look at:** (a) the side view, heights drawn ×112. The beam comes down at α = 0.0905°, and S1, 678 mm upstream,
passes 100 µm of its height, so it lights 63.3 mm of the surface (100 µm / sin α). A ray at height u in the beam
lands at x = u / sin α; the beam's centre lands at x = 5.8 mm. (a') The beam's height profile as the response
"physical" models it: a Gaussian 64 µm FWHM, cut by S1. (b) Along the footprint that profile is stretched
1 / sin α = 633 times: 64 µm becomes 41 mm. The light the data give, R(x) of the response "beam" (one light for
NX 11 + 12, 1 mm bins), follows it, and the bars show which stretch of the axis each level's usable columns see.
(c) The same seen from the arm, across the arm drawn ×8: the footprint turns with Det_Th (14° and 18°), and the
rays from one footprint point through S4 land on another column in each frame: x = +30 mm on column 91 at 14°
and 103 at 18°, x = +10 mm on 61 → 64, x = −10 mm on 34 → 31. (d) Over the scan the point x = 0 stays on the
direct-beam column c0; every other point moves across the columns, and its 2θ moves with Det_Th (x = 10 mm is
seen at 2θ 14.50° in the first frame and 18.64° in the last).

**Why it matters:** the light is a property of the beam on the surface, not of the detector. Since Det_Th moves
each footprint point across the columns, no factor per column can describe it (the response "fit" averages it
over the frames); one profile along x can, and that is what the response "beam" fits.

Functions: `footprint_length`, `level_map(response='physical'/'beam')`, `shared_beam`, `lit_stretch`,
`ray_geometry`, `column_at_source`, `frame_columns`.

### Case 13 — The model of the response "beam": counts = W × S(2θ) × R(x)
`case13_the_model.png` · NX scan 11, the frame at Det_Th 16.0°.

**Look at:** (a) one frame; its usable columns are 28–98. The drawing sums rows 15–486 per column; the fit uses
every pixel. (b) That frame column by column, on three axes: the detector column, its 2θ (top) and the
footprint point x it sees (below). The counts over the weight W (monitor × footprint area × polarisation, all
known) follow the model S(2θ) × R(x): the scattering at the column's 2θ times the light at its point. R alone
(dashed) is the smooth part; the peak is S's. (c) All 41 frames in the (2θ, x) plane: each frame samples it
along its own line (the frame of (a) and (b) drawn black), and the Det_Th scan sweeps the lines across the
plane. The rod at 16.65° stays at one 2θ for every x, except where x > 23 mm (case 15). (d) The two slices
that separate S from R: hold 2θ fixed (the bins at 15.32° and 17.47°) and N / W across the frames traces R(x);
hold x fixed (4.1 mm and 22.1 mm) and it traces S(2θ).

**Why it matters:** there are two unknown functions, one of 2θ and one of x, and a single frame sees each
column at one (2θ, x) only, so one frame cannot tell them apart. A Det_Th scan can, because it puts every 2θ
in front of many x and every x in front of many 2θ.

Functions: `frame_columns`, `_level_arrays` (the N, W and 2θ the fit sees), `source_positions`, `shared_beam`,
`light_at`.

### Case 14 — The fit: the scattering and the light in turn, one light for every Qz level
`case14_the_fit.png` · NX 11 + 12.

**Look at:** (a) the fit's two steps, alternated from R = 1: S(2θ) = ΣN / ΣW·R over each level's pixels in a
2θ bin, then R(x) = ΣN / ΣW·S over the pixels whose column sees x; R is scaled to mean 1 over its lit bins, and
each scan has its own scale. R after 1, 2, 3, 5 and 20 rounds: most of it is there after one. (b) S of each
level after 1 and 20 rounds, in the bins two or more frames see. (c) The largest change of R from one round
to the next falls geometrically, below 10⁻⁷ by round 20, where the reader stops; and the frames' χ²/dof about
the level's map falls from about 16 (level 1) and 5 (level 2) with no light to its floor after two rounds.
(d) The one light for the set against each level's own. Level 1 (41 frames over Det_Th 14.0–18.0°) finds
nearly the same light on its own; level 2 (4 frames over 14.0–14.3°) cannot, since its frames hardly move
across the columns, and its own light takes up part of its scattering. The join of the two levels on NX is
1.2038 ± 0.0151 with each level's own light and 1.1569 ± 0.0146 with one light; on 30 synthetic sets of this
layout (#500) the join read +31.8 % with each level's own light and −1.5 % with one.

**Why it matters:** the light is the beam's, so it is the same for every Qz level of a set; sharing it lets the
long level find it for the short one. Since #500 the reader fits one light per set by default
(`beam_levels='shared'`); 'each' is kept as an option.

Functions: `beam_response` (the figure calls it as `shared_beam` does, and refuses to draw if its 20 rounds
differ), `shared_beam`, `level_map`, `light_at`; `gid.pinhole_patch` (the joins). The study behind (d):
`docs/studies/gid_defaults_483/shared_light_500_summary.csv`.

### Case 15 — The checks: the frames over the model, and a known light found again
`case15_the_checks.png` · NX 11 + 12, and synthetic sets (`tests/synthetic/gid_pinhole.py`: NX 11 + 12's
layout, the beam `NX_BEAM`, centre 5.7 mm and FWHM 40 mm along the beam).

**Look at:** (a) what the model leaves: every column of every level-1 frame, counts over W·S·R, in the
(2θ, x) plane. 91 % of its 2914 columns are within ±20 % of 1, where counting noise alone would put 98 %.
Two places stand out. The rod at 16.65° is
missing where its columns see x > 23 mm, and the light's edge at x ≈ −14 mm is sharper than R's 1 mm bins.
(a') The rod frame by frame, with the light divided out, over the same of S. Its background is 0.88 to 1.09 in
every frame. The rod above it is −0.15 to 0.19 in the 3 first frames (Det_Th ≤ 15.3°) and 0.66 to 1.66 after.
In one scan the point x, the column and the time all move together, so this set cannot say which of them the
rod follows. (b) How well the frames agree, χ²/dof about each level's map (1: counting noise only):

| response | level 1 (41 frames) | level 2 (4 frames) |
|---|---|---|
| none | 15.96 | 5.44 |
| fit: a factor per column | 2.09 | 0.88 |
| beam, each level's own light | 2.70 | 1.13 |
| beam, one light for the set (the default) | 2.69 | 2.52 |

Level 2's 4 frames at one Det_Th agree with a light of their own by construction. "fit" frees about 100 column
factors, "beam" about 47 bins of x, so a lower χ² for "fit" on NX alone does not make it right. (c) On a synthetic
set with Poisson counts, the one light found lies within rms 0.024 of the generator's Gaussian; level 2's own
light, from its 4 frames, within 0.216. (d) The patched map summed over β, over the truth binned as the reader
bins it, on the same set with expected counts (no noise). The 5–95 % range of the ratio is 0.738–1.101 with no
response, 0.909–1.018 with "fit", 0.968–1.019 with one light. With counting noise (in brackets on the figure),
all three are dominated by the noise at the patch's low edge, which few frames see. The patch spans only the
2θ both levels see (13.4–15.7°).

**Why it matters:** the light divides out the frames' differences in the background, the bulk of every frame;
what is left on level 1 (χ²/dof 2.7) is not counting noise, and the rod's absence in the first frames is one
part of it that no light can model. How much of the 2.7 it explains is not measured here. The case for one
light rests on known truths: the light comes back (c), the map comes back (d), and the join comes back (case 14).

Functions: `level_map` (`consistency_chi2`; response 'none', 'fit', 'beam'), `shared_beam`, `light_at`;
`Experiment.gid` (the window's patch); `make_set` and `GIDTruth.binned_map` of the synthetic generator.

## Private data

The same figures can be drawn from another SPEC file, e.g. the owner's
private GID scans, without anything entering the repository:

    python tests/tools/pinhole_figures.py --spec sample_data/private/gid_scans_136-146/gid \
        --low 163 --high 165 --label "private GID file" --out sample_data/private/figures/pinhole

`--low` and `--high` are the low- and high-Qz GID scans (standing in for NX
11 and 12). Cases 12 to 15 then draw that pair, except what is synthetic
whatever the data: case 14 (d)'s join biases and case 15 (c), (d). `sample_data/private/` is git-ignored, and the script refuses
to write figures of private data anywhere else inside the repository.

## Provenance and credit

`tests/tools/pinhole_figures.py`, 2026-11-19 (redrawn 2026-11-20 for the
P39 fix), from the public NX school data; cases 9 to 11 (#483) by
`pinhole_figures_distance.py`, cases 12 to 15 (2026-12-07) by `pinhole_figures_beam.py`. Each figure's header
prints `git describe` of the code that drew it. The exact pixel transform is Mati Meron's IMG_COO_CONV (version 7.1,
horizontal pinhole configuration; `docs/reference_code/idl/img_coo_conv.pro`),
ported as `pinhole.pixel_angles`; IDL's footprint window (the option
`footprint='idl'`) is his PD_PIN_RANGE.
`ray_geometry` is an independent construction of the same geometry, and
`tests/test_pinhole.py` checks the two against each other to 1e-12 rad.
