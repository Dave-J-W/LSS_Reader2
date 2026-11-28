# Detector-data inventory for Stage 4 (#203, for #147)

GID guy (the non-cloud data session), 2026-11-28. Counts and shapes only: no file names, scan numbers, dates
or values. **Read** from the headers of every SPEC file in the private text copy, every per-point MCA file
beside them, and every HDF5 and bluesky JSONL file at the other station. No frame or spectrum was opened
beyond its shape. It updates `docs/studies/stage4_inputs/summary.md` (DATA_NEEDS row 6, 2026-11-24), which
has more on what each format would unblock.

- `inventory.csv`: every count below, one row each.
- `skeletons.md`: header skeletons a synthetic generator can copy, plus array shapes and the HDF5/bluesky
  layouts. Numbers are `<n>`, the digit runs of file names are `<n>`, and `#F #D #E #C #U` contents are
  removed. Motor and counter names are kept: they are the beamline's.
- Generators (private, `sample_data/private/gid/scripts/`): `detector_inventory.py` (counts, skeletons),
  `vortex_detail.py`, `hdf5_inventory.py`, `hdf5_detail.py`.

"Scans" below are scans with at least one data point. "Points" are data lines, so they count frames
**expected**. Frames on disk are fewer: `stage4_inputs` counted 196 1M scans with frames, against 253 with a
`#B5` line.

## 1. Pilatus 1M

| | |
|---|---|
| scans with `#B5` | 253 (196 with frames on disk; one beamtime is a partial copy without frames) |
| points | 8541 |
| frame | 1043 × 981 pixels, 32-bit TIFF |
| image folder | `pilatus1m/` |
| how a scan is marked | `#B5` present, after `#B0` (the frame name); no `#B1` |
| `#B5` fields | `x y D 0`: the beam pixel x and y, the sample–detector distance D in mm, and a fourth field always 0 |

## 2. Pilatus 200K with both modules

**None.** 6522 scans and 189469 points carry `#B0` without `#B5`. Every frame sampled (one per scan, 6506
scans in `stage4_inputs/frame_shapes.csv`) is one module, 487 × 195. No 487 × 407 frame exists in this
data.

## 3. Vortex, one and 7 elements (no Xspress3)

- **No Xspress3.** No header line mentions xspress, me7 or 7-element. The 7-element detector is read
  through EPICS MCA records, like the single Vortex.
- **939 scans** carry a `#V` line (45155 points). It names the per-point MCA file in one of two forms:
  `#V <n>_<n>_mca` (908 lines) or `#V vortex data:./vortex/<n>_<n>_mca` (167). The `#V` line does **not**
  say how many elements were read. Only the MCA file shows that.
- **1043 MCA files** in `vortex/` folders beside the SPEC files, one per scan, named
  `<datafile>_<scan>_mca`. Each file is a sequence of SPEC-style blocks, `#S <n> mca_save_point ...`:
  - one block per point for a single element (713 files);
  - one block per point **and element**, with `#@CHANNEL k`, k = 1…7 (330 files, all seven present in
    each).
- **Channels:** 4096 per element in every 7-element file (178325 spectra). Single-element files have 4096
  (6296 spectra) or 2048 channels (4104 spectra). An `@A` line holds 32 values, continued with `\`.
- **Points per 7-element file:** 1 to 201, median 27.
- **SPEC command of the 7-element scans:** `escan` 180, `getandsave_mca` 86, `ascan` 37, `a2scan` 27.
  So 180 `escan` (energy) scans hold all seven elements: the EXAFS target is present.

## 4. HDF5 / bluesky

- **HDF5: 100 files**, all from a Dante MCA at the other station (commissioning, not surface
  scattering). Each has a single top-level group, `entry` (NeXus-like areaDetector layout), with
  `entry/data/data` of 1 × 4096 uint16 (one spectrum) and per-count attributes (ICR, OCR, live time, real
  time, EPICS time stamps). The full tree is in `skeletons.md`.
- **bluesky: 309 JSONL files**, holding 307 start, 303 descriptor, 7652 event_page and 306 stop documents.
  Every data key is a scalar. The MCA spectra stay in the HDF5 files, linked only by file-name and
  number fields, with no `resource`/`datum` documents.
- No area detector and no liquid-surface scan was saved through bluesky.

## 5. Pilatus and Vortex in one scan

3 scans have both `#B0` and `#V`; none has `#B5`. The header shows both lines one after the other:
`#B0` (frame name), `#B1` (four numbers, as in every 200K scan), then `#V <n>_<n>_mca` (skeleton "pilatus_and_vortex" in
`skeletons.md`). `#L` is no help: it names both counters in every skeleton in `skeletons.md`, with or without the detector. Two of the three have a frame per
point and the MCA file; the third has frames but no MCA file (`stage4_inputs`).

## What this does not cover

- Frames were not opened here: their shapes come from `stage4_inputs` (one frame per scan).
- The 2048-channel single-element spectra were not traced to a beamtime or setting.
