# Three real Pilatus 1M frames from a run before 2019

Real Pilatus 1M reflectivity frames for the 1M work (F17, F18, #238). They come from a run before 2019, so the owner's release of pre-2019 data for figures (2026-11-25) covers them. They are anonymous: no file name, scan number, date or group.

| File | What it shows | Qz (Å⁻¹) | Exposure (s) | Spot offset from the beam pixel, rows / columns of the file (px) |
|---|---|---|---|---|
| `moving_1_first.tif` | a reflectivity series: low Qz, the spot nearest the beam pixel | 0.025 | 5 | −11.3 / +0.8 |
| `moving_2_middle.tif` | the same series: a frame between | 0.16 | 60 | −72.0 / +4.1 |
| `moving_3_last.tif` | the same series: high Qz, the spot farthest from the beam pixel (faint) | 0.30 | 120 | −134.9 / +14.2 |

- **Where they come from:** one reflectivity series. Each frame is the first frame of a one-point scan, with the detector arm set for that point. They are the series' two extremes with a clear spot, and one frame between.
- **The files.** These are TIFFs exactly as the detector wrote the pixels: int32, 981 × 1043 as stored, with −1 and −2 in the module gaps and bad pixels (75 683 of them).
  - They are rewritten without metadata: no date, serial number or exposure header. They are deflate compressed (0.5–0.9 MB each), and PIL reads them.
  - `lss_core.images.read_pilatus` gives an array identical to the original file's: checked for every frame when they were made.
- **The geometry** comes from the scans' `#B5` line:
  - the beam pixel is x 301, y 818 (file column, file row);
  - the sample–detector distance is 2809.0 mm;
  - the pixel is 0.172 mm.
- **`frames.csv`** gives each frame's spot in both orientations, with the counts in an 11 × 11 box about it and the background per pixel:
  - in the file's (row, column);
  - in the reader's (row, column), after `read_pilatus`'s 270° rotation: reader row = file column, reader column = 1042 − file row.
- **How the spot was found:** the peak of a 5 × 5 mean (a lone hot pixel is diluted 25×), inside the band in which the series' spot runs (file rows 600–830, columns 280–340). Then the centroid in 11 × 11 about it, with the background subtracted. Outside the band there are cosmic-ray hits brighter than the faint spot at high Qz.

**What the frames show (measured on these frames and the frames around them):**
- **The spot walks away from the beam pixel along the file's rows** (the reader's columns) as Qz rises: from row 818 down to 683.
  - The offset is proportional to Qz: 452, 450 and 450 px per Å⁻¹.
  - It is less than the full 2α·D/p, because the arm is moved for each point.
- **It also drifts 14 px sideways** over the series. The owner says this matches the geometry, so a box that follows the spot must follow it in both directions.
- **Each spot has a streak along the same axis.**

**How they were made:** by `sample_data/private/p1m/export_released_frames.py`, on the owner's PC only, from the owner's old archive. The note is `docs/notes/2026-12-01-pilatus-1m-frames-released.md`.
