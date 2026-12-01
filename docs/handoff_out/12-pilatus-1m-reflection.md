# Hand-off 12: the specular spot on real Pilatus 1M frames (#238)

For the data sessions on the owner's PC (Reflection guy, or GID guy). The owner, 2026-12-01: a data session is
finding Pilatus 1M frames; this is what they are for.

## What is known

- **#236, measured on real frames:** `#B5 x y D 0` lands on the direct beam. On the 1M the reflection moves along
  the columns: the spot stays on the beam's row and sits D tan 2α / p columns from the beam at smaller column
  index, within 1 px up to 55 px out, then 3–13 px short further out (not investigated).
  `docs/notes/2026-11-29-pilatus-1m-orientation.md`.
- **#239, built on synthetic frames:**
  - the reflectivity box follows the spot: it goes to the brightest pixel within `SEARCH_1M` = 15 px of the
    predicted position (`lss_core.reflectivity.frame_row(axis='columns')`, `spot_shift`);
  - `Experiment.reflectivity` keeps only the offsets over 2 px (`beam_offsets`), so the per-frame picture needs
    the runner below.
- **Not known:**
  - whether the box sits on the spot on every real frame;
  - from which Qz the spot is too faint, so that the brightest pixel is noise or a hot pixel;
  - what the far-out shortfall is: a shorter effective distance (a ratio below 1 at every offset) or something
    that grows with the offset (a tilt, the tracked stage).

## Questions

1. **Does the box follow the spot?** For each 1M reflectivity scan:
   - the frames whose spot is clear (net ≥ 5 errors) and not at the search's edge;
   - the median and largest |dx|;
   - how many frames stop at the edge (15 px), and from which Qz.
2. **The shortfall:** the measured over the predicted displacement, near (≤ 55 px) and far out. Is it one ratio (an
   effective distance) or does it change with the offset? Does it differ between beamtimes or energies?
3. **Is 15 px enough?** If frames with a clear spot stop at the edge, the window is too small there; if the far-out
   ratio is steady, `spot_shift` can take it and the window can shrink.

## How to run

    python tests/tools/pilatus1m_reflection.py --spec <SPEC files with 1M scans> --out sample_data/private/pilatus1m

- It takes every 1M scan whose frames step through Qz (`--scans` to choose), and reduces each frame as
  `Experiment.reflectivity` does: the window's default slit, background and errors.
- It writes `public_frames.csv` and `public_scans.csv` (labels R1M-01…, energy, Qz and pixel offsets only) and
  `key_private.csv`: label → SPEC file and scan. Keep the key private.
- It refuses an `--out` inside the repository unless it is under `sample_data/private/`.
- Tested on synthetic 1M frames: `tests/test_pilatus1m_reflection.py`.

## What to publish

- The two public tables, after reading them: copy them to `docs/studies/pilatus1m/` with a short `summary.md`
  answering the three questions.
- A plot of dx against the predicted displacement, per scan, if it helps. These are reflectivity-frame offsets,
  geometry only, and fall under the rules for derived numbers.
- **Never:** the key, frame images, file names, scan numbers or dates (AGENTS.md, the `sample_data/private/` row).

## How to judge

- **A box on the spot:** |dx| and |dy| of a few px, smoothly varying with Qz.
- **A jump to the window's edge,** or |dy| of several px, means the box found something else. Say from which Qz
  this happens.
- **The ratio:** near 1 up to 55 px (as #236 found). One steady value far out points to an effective distance.
  A trend with the offset points to geometry the formula leaves out.

## Not asked

- The Qz offset from where the reflection lands (F42) on the 1M: `lss_core.detector_qoff` still fits a row
  profile, so it needs a column version first (main man, #148).
- The foils at 30 keV: too few usable joins there (#242).
