# The specular spot on real Pilatus 1M frames (hand-off 12, #330)

**What was run:** `tests/tools/pilatus1m_reflection.py` (#238's `SpotTrack`, the window's default slit,
background and errors), on six private runs of Pilatus 1M reflectivity scans. Four runs are from before 2019
(R1M-01…13, 20 and 30 keV) and two are newer (R1M-14…161, 30 keV). That makes 161 scans and 1208 frames. The
tables in this folder are its public output: labels, energy, Qz and pixel offsets only.

**How it is known:** the tables were read by a script (counts, per Qz, per kind). The frames behind every failure
named below were looked at locally (close-ups of the searched rectangle, private). The run's key, the frames and
the close-ups stay private.

- `public_frames.csv`, one row per frame:
  - `still_px`: where a still detector puts the spot (D tan 2α / p);
  - `along_px` and `across_px`: the box's centre from the beam pixel;
  - `dx_px` and `dy_px`: its miss from the track's prediction;
  - `found` and `snr` (net / error);
  - `at_edge`: within 2 px of the searched rectangle's edge.
- `public_scans.csv`, one row per scan:
  - `kind`: followed when every clear frame after the first is within 6 px of the beam, moving otherwise, and
    unclear with no clear frame after the first;
  - the offset per Å⁻¹ along and across;
  - `over_still`: the motion over a still detector's;
  - the first frame's lag;
  - `max_miss_px`.

## 1. Does the box sit on the spot on every frame?

**On most frames yes. On about a fifth of them it doesn't, or the frame's error is NaN.**

| | scans | frames | found | clear (snr ≥ 5, not at the edge) | at the edge | median miss |
|---|---|---|---|---|---|---|
| before 2019 | 13 | 248 | 214 | 159 | 2 | 1–2 px |
| newer | 148 | 960 | 904 | 452 | 54 | 1–4 px |

- **Before 2019** (Qz −0.04 to 0.13): where the spot is bright the box sits on it, within 1–2 px of the
  prediction, with a smooth offset in Qz.
  - The frames not found or not clear are faint: snr below 5, mostly at a scan's ends and in one run whose
    spot is weak throughout (R1M-08…12, median snr about 1 at Qz 0.05–0.10).
  - One scan breaks the track (R1M-03, from Qz 0.097). Its frames' brightest pixel holds 2 counts, yet the
    search "finds" a box: with a median of 0 the test asks for only 5 counts in 3 × 3 pixels. On two frames the box
    lands on a module gap, and on the third the centroid comes out at 6.6 × 10¹⁶ px. That is a reader defect (below).
- **Newer runs:**
  - Below Qz 0.3, where the spot is bright (median snr 800–2200), every frame is found. Most are found where
    the scan's kind puts the spot, and the misses on a scan's first frame are only the distance from the beam.
  - Above Qz 0.6, 16–24 % of the frames aren't found, and a third of the found ones aren't clear.
  - **203 of the 691 frames below Qz 1.25 (29 %) have a NaN error,** so they can't count as clear, however bright.
    In every case looked at, a box covers some of the 1M's module-gap pixels (stored as −1) or a bad pixel. Their
    √(−1) makes the box's error NaN, and the −1s are summed into its value. The spot of a still-detector scan
    crosses a gap near 108–129 px from the beam at Qz 0.14–0.17. Some spots sit beside a gap for half a scan.
    That is a reduction defect on the 1M, not only a tracking one (below).
  - Of the 54 frames at the edge, 41 are at Qz above 1.2, which isn't reflectivity (below, in 2). Most of the
    rest are in followed scans at Qz 0.3–0.5 (below, in 3).
  - Two scans' frames are empty (every pixel 0): nothing to find.

## 2. Is each scan's kind right?

- **Still detector, the spot moving toward smaller columns** (newer runs): 89 scans are called moving.
  - Most give −700 to −786 px per Å⁻¹ along and `over_still` 0.90–1.01. That is a still detector, as #335
    measured (742–758 px per Å⁻¹).
  - Sideways it is 0 to −22 px per Å⁻¹.
- **Followed by the 1M's stage:** 16 scans are called followed.
  - In most of them the first frame is already at the beam.
  - Where it isn't, the lag is 141–144 px in three scans, as #338 found ("about 144 px out"), and 51 px in one.
  - Later frames stay 0–3 px from the beam.
- **Moving the other way** (before 2019): eight scans (R1M-02…08, R1M-10) give +243 to +255 px per Å⁻¹ at 30 keV
  and +445 to +470 at 20 keV. That is `over_still` −0.24 to −0.30, a quarter to a third of a still detector's
  motion, in the other direction, as #338 found (450 px per Å⁻¹). R1M-01, R1M-11 and R1M-13 come out "followed"
  only because their Qz range is too short, or too close to 0, for the spot to move 6 px. Their kind says
  nothing.
- **Wrong or meaningless kinds:**
  - **21 scans called moving are followed, or nearly** (`over_still` within ±0.1). In the 17-frame scans the
    stage takes two or three frames, not one, to catch up: the spot is still at −145, −166 and −186 px at Qz 0.20,
    0.24 and 0.28. Elsewhere, one or more later frames have the box off the spot by 7–36 px (below, in 3). The
    rule "every clear frame after the first within 6 px" is too strict for both.
  - **Eight scans give `over_still` 0.13–0.44.** Their tables mix frames near a still detector's place with
    frames at one fixed place or by the beam, so these are probably not partly-following geometries. In the one
    looked at (R1M-97), the box stays at a module gap's edge for half the scan.
  - **30 scans run entirely at Qz 1.6–3.0, and 15 more cross Qz 1.25.** These aren't specular reflectivity. The
    runner took them because their frames step through Qz. There the box finds bright scattering far from the
    beam, wandering by hundreds of px. Their kinds and rates mean nothing.
  - **42 newer scans are unclear:**
    - 20 mostly because of the NaN errors;
    - 12 weak (snr below 5);
    - 10 mostly not found, two of them empty;
    - 2 mixed.

## 3. Where does it fail? (words only)

1. **Module gaps.** The spot often sits on or beside one of the 1M's vertical gaps.
   - The box then holds tens of −1 pixels (up to 84). Its value is
     summed with them, and its error is NaN.
   - With a near-zero sum around the peak, `peakLocate`'s centroid divides by almost 0, and the track's next
     search rectangle covers half the frame.
2. **A streak along the beam's row** (followed scans, newer runs, Qz above 0.3).
   - A bright line runs along the row from the beam toward larger columns, 20–40 px long.
   - The brightest 3 × 3 box is on it, 10–36 px from the beam, rather than at the spot by the beam.
   - Because each search covers the last frame's box, the box walks out along the streak frame by frame (a
     ratchet). That gives the "at the edge" frames and the wrong "moving" kinds.
3. **Edges of a bright patch** (newer runs, Qz 0.8–1.2, where no spot is visible). The frame shows a brighter
   rectangular region, a shadow's or an illuminated area's edge. Its corner beats the region's median box by
   5 σ, so the box sits there, "found" though there is no spot: a constant 39 px from the beam in the scan looked
   at, and by the tables 68 px in two others.
4. **Faint frames** (before 2019). At a median of 0 counts the test needs only 5 counts in a 3 × 3 box, so noise
   is "found". Once, that led onto a gap (item 1).
5. **Not reflectivity** (Qz 1.6–3.0): bright scattering features far from the beam, out of scope.

## What follows (issues)

- **#463, the 1M's gap and bad pixels in the reflectivity boxes:** NaN errors and −1s summed into the value.
  PILATUS3 frames already leave such pixels out and scale by n / m (#391). The 1M needs the same.
- **#464, the tracker:**
  - `peakLocate`'s centroid over negative pixels;
  - a centre outside the frame accepted into the history;
  - the found test at low counts;
  - the ratchet along a streak.
- **#464, the runner:**
  - skip scans above about Qz 1.25;
  - let a followed scan's lag span the first two or three frames, and tolerate an isolated stray frame.

Regenerate: `python tests/tools/pilatus1m_reflection.py --spec <the six SPEC files> --out sample_data/private/pilatus1m`
(the files are private; `key_private.csv` maps the labels back to them). Then copy the two public tables here.
