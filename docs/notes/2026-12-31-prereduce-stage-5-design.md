# 2026-12-31: pre-reduction stage 5, the design for kept sums, with numbers (#937)

Stage 5 of the pre-reduction refactor ([#929](https://github.com/Dave-J-W/LSS_Reader2/issues/929)): a switch of the
divisor or the absorbers without reducing again. This note is the groundwork: what a switch costs today, what the
kept sums would take, which caches give a stale result now, and the order of work. No reduction code changed. The
tests are `tests/test_prereduce_no_stale.py`. Background: `2026-12-27-pre-reduction-walkthrough.md` §5.

- **Date, who:** 2026-12-31, a subagent of the perf session (task #937, asked by the owner: "Let's implement
  everything you've just said to me, in a methodical fashion"; decisions become options, the same day).
- **How it is known:** **measured** where a number is given: scratch scripts, not committed, on commit 3824e320 (the
  refactor's stages 1, 2, 4 and 6, before any of stage 5). The public NX file, a plain Python process with no Qt,
  `LSS_READER_PROCESSES=0`, threads at their default on 4 CPUs, the disk cache off, one run per setting. **Read
  only** where the code is described.

## 1. What a switch costs today (measured)
Each reduction was run with the settings Monc → Monp → time → Monc → absorbers in → Monc, then the same five switches
again, in one process. **Cold** is the first reduction in a fresh process: no frame in memory, the OS file cache warm.
**Warm** is a switch after another setting in the same process. Frames decoded from disk were counted by wrapping
`images._read`. A warm switch read **no frame and no header** from disk in any reduction.

| Reduction | Cold | Warm, a setting new to the process | Warm, a setting seen before |
|---|---|---|---|
| GID map, NX 11, 41 frames (`Experiment.gid`, response 'beam', distance 'calibrate') | 17.6–19.9 s (15.1–17.5 s of it the distance calibration) | 17.0–19.9 s (14.9–17.7 s calibration) | 2.0–2.3 s |
| Reflectivity, NX 6–9, 96 frames (the layout's keywords) | 2.32–2.42 s | 1.21–1.40 s | the same |
| Summed cut, NX 6, 19 frames (the GIXOS page's `Pix V` cut, band 43–51) | 0.23–0.25 s | 0.049–0.055 s | the same |
| Burn, NX 15, 21 frames (the Reflectivity page's call; the data make it a GID burn) | 1.33–1.76 s | 0.76–1.26 s | the same |

**The GID page's own job** (`expgui.gid.gid_job`: the map, the Qxy cut, its fits and the rod, with `MapKeep`'s two
maps): 18.7 s for the first map. A new setting took 18.0–20.4 s. A switch back to either of the two maps kept took
0.014 s. Monc again, once its map had left the keep, took 3.0 s: its distance was still in `_DISTANCE_CACHE`.

**Where a warm switch's time goes** (cProfile, one switch each):
- **GID:** the distance is calibrated again on every switch to a setting not calibrated before in the process.
  `_distance_key` holds each frame's monitor (the divisor's number) and `GIDParams.normalise` ('absorbers' or
  'monitor'). One calibration took 24.9 s profiled
  (15 s without the profiler). Of that, 17.7 s went to the single frames over the distance grid (94 passes: 10.6 s
  the 1,576 peak fits, most of 5.6 s each column's geometry at each distance) and 6.9 s to the level's light (`level_light`,
  two level maps). The map itself, with its distance cached, took 2.9 s profiled:
  - the rays' geometry and source positions: 1.0 s;
  - the beam response fit: 0.56 s;
  - `_level_arrays`: 0.36 s;
  - `digitize`: 0.31 s;
  - the 41 frames from the cache: 0.09 s.
- **Reflectivity:** 2.0 of 2.3 s profiled was the patch's bootstrap of its step errors (`bootstrap_step_error`, 673
  joint fits). The program runs it on worker processes; this run did it in-process. The frames' part (`openFile`
  and `frame_row`, 96 frames) took 0.24 s.
- **Burn 15:** the trends' fits took 0.68 s and the peak fits 0.30 s, of 1.09 s profiled.
- **Cut:** all 0.05 s is the per-pixel normalisation and sum of frames already in memory.

**The calibrated distance under each setting** (NX 11, the real calibration, the cache emptied before each):

| Setting | Distance (mm) | Error (mm) | Note |
|---|---|---|---|
| Monc | 265.90954 | 1.241 | |
| Monp | 265.90987 | 1.241 | 3.4e-4 mm from Monc's |
| counting time | 265.91014 | 1.241 | 6.0e-4 mm from Monc's |
| absorbers in, per photon, no gain, 50 µm Al per unit | 265.90954 | 1.241 | Monc's to the bit |

The divisor moves the distance by 2e-6 of it, or 5e-4 of its error. The frame's scale (absorbers, gain, per photon,
foils) does not move it on NX 11. Read, not measured: the divisor reaches it through the light, which is fitted on
monitor-weighted frames; a single frame's peak fit does not depend on that frame's own monitor.

## 2. What the kept sums would take
**GID NX 11, measured** by instrumenting a run (the arrays `pinhole._level_arrays` makes for the map's one level):
- **The frames and the map:** 41 frames, rows 15–486. The level's grid is 186 (2θ) × 496 (β) = 92,256 cells. The map
  keeps 178 × 459 = 81,702 of them.
- **What each frame touches:** 30,499–36,663 cells (mean 33,449), a strip about 71 columns wide. It uses 33,616
  pixels on average, so each cell it touches holds about one of its pixels (a cell is one column by one row). Each
  (frame, cell) pair is reached from one column only: 1,371,390 pairs counted either way.
- **Dense, per frame per cell:** 41 × 92,256 = 3.78 million numbers per array, 30 MB at float64. Two arrays (ΣN and
  ΣW without the normalisation) take 60 MB; with a background (ΣV), three take 91 MB.
- **Sparse:** 1.37 million entries. At 22 bytes each (a cell index, int32; its column, int16; ΣN and ΣW, float64)
  that is 30 MB, 41 MB with ΣV. The frames themselves take 31 MB in the image cache (41 × 487 × 195 × 8 bytes).
- **So** the sparse sums are about the size of the frames. What they save is the geometry (1.7 of the map's 2.9 s
  profiled), not memory. #937's dense bound (a 500 × 500 map over 300 frames, 75 million numbers) stands. On NX 11
  sparse is 0.36 of dense.

**The other reductions, computed from their shapes (not instrumented):**
- **Reflectivity:** about 20 numbers a frame: three boxes × (ΣN, ΣV, pixels summed, full counters), the flags and the
  normalisation's inputs. NX 6–9 (96 frames) would take 15 KB.
- **The cut:** each frame's raw profile along the cut, counts and variance, 487 × 2 × 8 bytes = 7.8 KB a frame. NX 6
  (19 frames) would take 148 KB.

## 3. The caches, checked (`tests/test_prereduce_no_stale.py`, measured: 89 pass, 7 xfail strict, 13 s on 2 workers)
Every field of `PreReduction` but `dead_time` (one model, nothing to switch to) is switched from the setting it is
read with. After the switch the result must be what a fresh process makes (every cache emptied, the file read again),
to the bit. Where the field moves the result on the data, the test also checks it is not the old one.

**Fresh after a switch:**
- `images.CACHE` holds frames as stored; the flat field is applied after it.
- `pilatus3.frame_errors` is keyed on the file alone. Its one caller asks for it only for the exact reading.
- `mcafiles.read_mca`: Fluorescence and EXAFS on the synthetic line, the Vortex options included.
- `_DISTANCE_CACHE`, for every field its key holds.
- `qres_run`'s edges.
- `timeline.build`'s kept height fits.
- `MapKeep`'s key, for each key of the layout's setting.
- The Reflectivity Raw page's frames, the old GUI's preference included.
- The GIXOS Raw page, once it is shown again.

**Stale today** (each an `xfail(strict=True)`; nothing changed here):
1. **`_distance_key` leaves out each frame's scale** (`calibrated_foils`, a frame's gain), which `set_distance` reads
   in `strongest_peak`. A calibration made with the calibrated foils is then given for 50 µm Al per unit. On NX 11
   the distance is the same to the bit (one scale per level), so no NX map is stale.
2. **`flat_field` None stands for `images.FLAT_FIELD_EXACT`.** That is the old GUI's preference "PILATUS3: as
   camserver stored", which `prefsdialog` sets while both windows run. Two caches are keyed on the setting as stored,
   not on the reading it stands for:
   - `qres_run`'s edges: scan 6's sigma_Q is given as 3.0e-8 where a fresh run gives 9.8e-8;
   - GID's `MapKeep`: NX 12's map read exactly is given for the stored reading.
3. **The GID Raw page** does not read its frames again when a setting changes while it is on show. Shown again, it
   reads its views again but keeps the image on show (`show_frame` reuses an image of the same index).
4. **The GIXOS Raw page** does not read again when a setting changes while it is on show. Shown again, it does.
5. **The GISAXS Raw page's key** (`GISAXSModel.frame_key`) leaves out `settings['divide']`, but its frame is read with
   it (`map_kwargs`). The frame stays stale on show and after.

**Read, not tested:**
- In GISAXS's raw-counts mode, `map_kwargs` passes no `PreReduction`, so the Pilatus tab's flat field and bad-pixel
  pass do not reach the frame.
- The Reflectivity Raw page labels its count chart "counts / Monc" whatever the divisor.

## 4. The design
**What is kept:**
1. **Each Pilatus frame's region sums of raw counts:** ΣN, ΣV (camserver's variance where the reading is exact, else
   N), the pixels summed and left out, and the full counters. A region is what a reduction asks for:
   - Reflectivity's three boxes, after the tiers and the bad-pixel pass;
   - a cut's band, as a profile;
   - GIXOS's band.
2. **Each frame's normalisation inputs, never the number:** every divisor's value (Monc, Monp, Seconds, 1: SPEC
   columns, free), the scan's gain factors, and the absorber setting. The number is worked out at use by
   `prereduce.frame_factors` (stage 2), so a switch only divides again.
3. **GID: each frame's cells, sparse:** (cell, column, ΣN, ΣW_geometry, and ΣV with a background), where W_geometry is
   area × polarisation, without the frame's monitor and scale and without the response. Each frame's columns also
   keep their source position and their 2θ per mm of distance (#498, the distance's error on the map). A switch
   then:
   - sets each frame's s_f = monitor_f / scale_f;
   - fits the response 'beam' again on the kept entries (it depends on s_f; 0.56 s today);
   - sums ΣN / Σ s_f R_f(column) W_geometry per cell, one bincount (0.09 s today);
   - fits the scans' and levels' joins again (they are fits on binned sums).
4. **GID's calibrated distance**, keyed on what it reads: the counts and geometry, each frame's monitor (for the
   light) and scale (for `strongest_peak`), and the rows. The calibration is 15 of a switch's 17 s. Two changes stop
   it running again on a switch. Each is a decision for the owner, and an option in GID's settings:
   - **a.** `strongest_peak` reads the monitor alone, as `level_light` already leaves the scale out. The scale then
     leaves the key, and absorbers in or out and per photon stop calibrating again. The distance moves only where a
     level mixes scales: none on NX.
   - **b.** The distance is always calibrated per Monc, whatever the divisor: it is geometry. A switch of the divisor
     then stops calibrating again. The distance moves by up to 6e-4 mm on NX 11 for Monp or the counting time
     (2e-6 of it, 5e-4 of its error).

**Where, and its keys:**
- **The frames' sums:** an object the `Experiment` holds, as it holds `_beam_fits` (say `lss_core.kept.FrameSums`).
  Its key: each frame's `file_key`, the region, the geometry inputs, and the reading (the flat field resolved to
  exact or stored, the bad-pixel pass). Never the divisor, the gain, the absorbers or per photon.
- **GID's cells:** keyed on the frames' file keys, the reading, and the geometry fields of `GIDParams` (qz_decimals,
  arm_correction, footprint, the row range, the pinhole distance, angles, the shared edges). Never normalise, gain,
  absfac or calibrated_foils.
- **The reading in every key is resolved:** `flat_field` None becomes the value `images.FLAT_FIELD_EXACT` has then.
  Stale item 2 shows why.
- **Memory:** one budget with `images.CACHE` (least recently used first). GID's cells take 30–40 MB a 41-frame set.

**Costs, stated:**
- **Memory:** GID about the frames' size again; Reflectivity and the cuts kilobytes.
- **The first reduction is not faster.** GID's first map stays at 18 s: it calibrates once, whatever a and b
  decide.
- **Numbers move only at rounding** (the refactor's 1e-12 relative). Decision b moves the distance as said.

**What the profiles suggest a switch would cost** (estimated from the times above, not measured):
- **GID:** about 1 s for the map (the response, the bincount, the joins and the products). Without a and b, a
  switch to a setting not calibrated before still adds the calibration's 15 s.
- **Reflectivity:** about 1.1 s in one process, the patch's bootstrap (the program spreads it over worker
  processes). The kept box sums save about 0.2 s.
- **The cut:** near nothing.
- **The burn:** about 1 s, its fits.

## 5. Order of work
1. **Make today's stale keys fresh**, each a small change that turns its xfail green:
   - the reading resolved in `MapKeep`'s, `qres_run`'s and the Raw pages' keys;
   - `GISAXSModel.frame_key` takes `settings['divide']`;
   - the GID and GIXOS Raw pages read again when their key changes on show, as GISAXS's `sync` does;
   - GID's `show_frame` drops an image of other views;
   - `_distance_key` takes each frame's scale and gain, or decision a.
2. **The owner's decisions a and b:** options in GID's settings, each with its `OUTPUT_DECISIONS` row.
3. **GID's kept cells** (the largest gain), behind `tests/test_prereduce_no_stale.py`.
4. **Reflectivity's and the cuts' kept region sums:** small on NX. They matter most on the 1M, where a frame's pixel
   errors cost about 45 ms (scaled from the 100K's 4.4 ms, not measured).
5. **Timings before and after** in the pull request, on the measurements of §1.
