# Hand-off 12: the specular spot on real Pilatus 1M frames (#238)

For the data sessions on the owner's PC (reffer, or GID guy). The owner, 2026-12-01: a data session is finding
Pilatus 1M frames; this is what they are for. Revised 2026-12-01, after the reader started finding the spot frame
by frame. The first version measured offsets from a fixed prediction, which real frames showed doesn't hold.

## What is known

- **#236, on real frames:** `#B5 x y D 0` lands on the direct beam, and on the 1M the reflection moves along the
  beam's row (`docs/notes/2026-11-29-pilatus-1m-orientation.md`).
- **#335 and #338 (reffer, real frames; numbers only):**
  - in a 2026 run's low-angle scans the spot moves by D tan 2α / p toward smaller reader columns
    (742–758 px per Å⁻¹);
  - in its specular scans above Qz 0.2, the 1M's stage (`PD1M_X`, `PD1M_Z`) follows the reflection: the spot stays
    3–4 px from the beam, except on the first frame (about 144 px out);
  - in a run before 2019 the spot moves the other way, by 450 px per Å⁻¹, and drifts sideways (14 px over the
    series);
  - SPEC doesn't say which kind a scan is.
- **The reader now (2026-12-01, `lss_core.reflectivity.SpotTrack`, C90):**
  - scripts (`Experiment.reflectivity`) and the window's Ref Patch find the spot on each frame;
  - each frame searches the beam's row from the beam pixel to where the spot would be if it went on as before,
    `SEARCH_1M` = 15 px beyond, for the brightest 3 × 3 box, and the box is centred there;
  - "as before" means the last spot's offset scaled by Qz / its Qz; on a scan's first frame the search covers
    D tan 2α / p either way;
  - a frame with no clear box (5 σ over the region's median) keeps the box at the prediction.
  - On synthetic frames of the three kinds (`tests/synthetic/pilatus1m.py`), every spot is found within 1 px.
- **Not known:**
  - whether that holds on every real scan;
  - from which Qz a spot is too faint to find;
  - whether anything brighter than the spot sits in the searched stretch: a direct beam passing the sample, a hot
    pixel the 1M doesn't flag, diffuse scattering.

## Questions

1. **Does the box sit on the spot on every real frame?** For each 1M reflectivity scan:
   - how many frames are found and clear (net ≥ 5 errors, not at the search's edge);
   - the largest miss of the track's prediction (`max_miss_px`);
   - any frame at the edge or not found, and from which Qz.
2. **Is each scan's kind right?** Moving or followed; the offset per Å⁻¹ along and across; the motion over a still
   detector's (1 still, negative the other way, near 0 followed). Do they match what you know of the run?
3. **Where does it fail?** Look at the close-up (the window's ROI panel, or the frame) of any frame found off the
   spot, at the edge, or not found, and say what was there instead. Describe it in words only.

## How to run

    python tests/tools/pilatus1m_reflection.py --spec <SPEC files with 1M scans> --out sample_data/private/pilatus1m

- It takes every 1M scan whose frames step through Qz (`--scans` to choose). Each frame is reduced as
  `Experiment.reflectivity` reduces it: the same tracker, the window's default slit, background and errors.
- It writes two public tables, with labels R1M-01…, energy, Qz and pixel offsets only:
  - `public_frames.csv`: the offset from the beam along and across, the still detector's offset, the miss from
    the prediction, found, strength, at the edge;
  - `public_scans.csv`: the kind and the rates.
- It also writes `key_private.csv`: label → SPEC file and scan. Keep the key private.
- It refuses an `--out` inside the repository unless it is under `sample_data/private/`.
- Tested on synthetic 1M frames of the three kinds: `tests/test_pilatus1m_reflection.py`.

## What to publish

- The two public tables, after reading them: copy them to `docs/studies/pilatus1m/` with a short `summary.md`
  answering the three questions.
- A plot of the offset against Qz per scan, if it helps. These are offsets of the specular spot from the beam,
  geometry only, and fall under the rules for derived numbers.
- **Never:** the key, frame images (2026 frames stay private, owner 2026-12-01), file names, scan numbers or dates
  (AGENTS.md, the `sample_data/private/` row).

## How to judge

- **A box on the spot:** found, a miss of a few px, the offset smooth in Qz (or steady by the beam when followed).
- **A miss of many px, a frame at the edge, or one not found** means the box found something else, or nothing.
  Say from which Qz, and what the frame shows there.
- **The kind and the rates:**
  - a still detector gives `over_still` near 1;
  - a following stage gives `followed` with a first-frame lag about D tan 2α / p;
  - anything else is worth a sentence.

## Not asked

- The Qz offset from where the reflection lands (F42) on the 1M: `lss_core.detector_qoff` still fits a row
  profile, so it needs a column version first (main man, #148).
- The foils at 30 keV: too few usable joins there (#242).
