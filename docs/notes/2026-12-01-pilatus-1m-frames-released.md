# Three real Pilatus 1M frames from before 2019 are public; the 2026 frames stay private (2026-12-01)

- **Date, who:** 2026-12-01, Reflection guy (data session on the owner's PC), on the owner's instructions.
- **How it is known:** the rulings are the owner's, given in that session. The frame facts were measured on the frames and on the frames around them (private surveys).

## The rulings

- **The owner asked for real 1M frames:** some from a 2026 run, and three from a run where the spot moves on the detector (its extremes of movement and a frame between).
- **The 2026 frames stay private.** No frame of 2019 or later is published; only derived numbers from them are.
- **The three moving-spot frames come from a run before 2019.**
  - The release of pre-2019 data for figures (2026-11-25) covers them.
  - They are reflectivity frames, and the run is labelled only "before 2019".
  - They are in `sample_data/pilatus1m_released/`; its `README.md` and `frames.csv` give the numbers.
- **GID images stay restricted.**

## Where the frames come from

- **The owner's data drive** holds 1M frames from two 2026 runs:
  - In one, the 1M recorded only direct-beam alignment. The spot stays on the beam pixel, and only fades as the beam is blocked.
  - In the other, the spot moves only in low-angle scans.
- **The old archive** (the `.tgz` on the owner's PC) holds 1M frames from ten more runs, five of them before 2019.
  - 1313 frames of sample scans from the four larger pre-2019 runs were extracted.
  - In the reflectivity series of two of them, the spot walks steadily away from the beam pixel as Qz rises.
  - The three frames come from one such series.
- **The three frames:** one-point reflectivity scans at Qz 0.025, 0.16 and 0.30 Å⁻¹. The spot is 11, 72 and 135 px from the beam pixel along the file's rows, and drifts 1–14 px sideways.
  - Qz 0.30 is the highest point of the series whose spot is clear. Above it, cosmic-ray hits are brighter than the spot.
- **What was removed:** each file's tags: its date, the detector's serial number, the exposure header and the software string. The pixels are unchanged, checked bit for bit through `read_pilatus`. No file name, scan number, date or group is published.

## What the frames say for #238

- **The spot moves along the reader's columns in both runs, but in opposite directions.**
  - In the 2026 run's low-angle scans it moves toward smaller reader columns, by 742–758 px per Å⁻¹ (#236). That is the full 2α·D/p.
  - In the pre-2019 series it moves toward larger reader columns, by 450 px per Å⁻¹. The arm is set for each point there.
  - So neither the direction nor the size of the shift can be fixed per detector. The scan's arm motors, or a search for the spot, must decide.
- **The pre-2019 spot also drifts sideways:** 14 px by Qz 0.30.
  - The owner, 2026-12-01: "the sideways drift is a good sign, that matches the geometry".
  - So a box that follows the spot must follow it in both directions, not only along the columns. The geometry behind the drift is not worked out here.
- **In the 2026 run's specular scans above Qz 0.2, the detector arm follows the reflection** (derived numbers only; the frames are private).
  - The spot stays 3–4 px from the beam pixel.
  - The first frame of each such scan is the exception: it sits about 144 px out, as if the arm had not yet moved.
- **What follows the reflection is the 1M's own stage,** `PD1M_X` and `PD1M_Z`, not the arm motors. (Read in the beamline's count macro, not measured.)
  - When the macro's 1M-tracking option is on, it moves them before each point:
    - `PD1M_X` from 2θ;
    - `PD1M_Z` from the incidence angle and the distance.

    That keeps the reflected beam at a fixed place on the detector.
  - **The SPEC file can't tell the two kinds of scan apart:**
    - it gives `PD1M_X` and `PD1M_Z` only at each scan's start, on its `#P8` line, not per point;
    - it doesn't record whether tracking was on;
    - in the 2026 run, the start values change with Qz in moving scans as well as following ones.

    So the reader can't tell a following scan from a moving one from the file. It has to search for the spot, seeded by the previous frame. A next scan's `#P8` shows only where the stage ended.
