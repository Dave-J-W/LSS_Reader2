# The interleaved GID/MCA example run: its shape (#207, for #206)

GID guy (the non-cloud data session), 2026-11-28. Counts, shapes and elapsed times only: no frames,
spectra, peak positions, dates, file names or scan numbers (owner, 2026-11-19).

- **Read** from the SPEC headers and data columns of every scan in the file, and from the per-point MCA
  files of its MCA scans.
- **Not opened:** frames and spectra, apart from the spectra's channel counts.
- Generators (private, `sample_data/private/gid/scripts/`): `dynamics_find.py` (the search) and
  `dynamics_shape.py` (this shape, and the skeletons below).

## Which run

**One run fits.** The search went through all 8255 scans of the private copy. It looked for stretches where
GID scans (`#B0`, Det_Th ≥ 2°) and MCA scans (`#V`) alternate, with up to 3 other scans between them. Only one
SPEC file, in one beamtime, has long stretches: about 150 switches between GID and MCA. The next best
file has 8 switches: mostly MCA scans between height scans, with 19 GID scans in all. So the owner was not asked
to choose.

## The shape

The file has 446 scans over 62.7 elapsed hours. Every scan is one of these kinds (codes in brackets, used
in the pattern below):

| Kind | Scans | SPEC command | Points per scan | Count time | Detector |
|---|---|---|---|---|---|
| **GID step** (g) | 90 | `ascan ih <n> <n> <n> <n>` with **zero range** (start = end): a time series at a fixed position | 26 (62 scans); also 10, 58, 59 | 15 s (68 scans), 10 s (22) | Pilatus 200K, one frame per point, 487 × 195 |
| **MCA step** (v) | 75 | `ascan ih`, zero range | 25 (68 scans); a few shorter | 15 s | Vortex, **single element**, 4096 channels |
| **GID map** (M) | 64 | `ascan dth <n> <n> <n> <n>` (Det_Th scanned) | 50–73 | 10 s | Pilatus 200K |
| **XFNTR** (x) | 27 | `hklscan` (8 numbers) with `#V` | 25–31 | 15 s | Vortex, single element |
| other MCA (o) | 5 | `getandsave_mca` (2), short `ascan`/`a2scan` | 0–28 | 1–5 s | Vortex |
| **alignment** (b) | 185 | `a2scan sh <n> <n> oh <n> <n> <n> <n>` | about 30 | 1 s | Pilatus 200K at Det_Th 0 |

**Order.** The file starts with a GID-only phase: 22 GID steps and 24 GID maps, with alignments between
them. After that comes the alternation. One **cycle** is `b v g`: an alignment, an MCA step, then a GID
step. 68 such cycles run, in stretches of 3 to 13 MCA steps. About 9 times the cycles are interrupted by a
block of GID maps (usually 4 `dth` scans, in two pairs, with alignments between) and XFNTR scans (usually
2 `hklscan`s). The file ends with such a block: maps, then two XFNTR scans. So XFNTR and the patched GID
maps are not only at the end. They recur through the run, which suits the Dynamics tab's time axis.

Skeleton of the order (each letter one scan; `b` alignment, `g` GID step, `M` GID map, `v` MCA step,
`x` XFNTR, `o` other MCA):

```
bbbbbbMgbgbMgbgbMMbMMbbbbbbbbbbboobbgbgggbgbgggbMMbMMbMMbMMbggbgbgbgbMMbMMbbgbgbgbMMbgbMMbMMbgbbbxbobxbxbxbx
bbvgbvobvgbvgbvgbbvgbvgbvgbvgbvobMMbMMbvgbvgbvgbbvgbvgbvgbvbMMbMMbxbxbvgbvgbvgbvgbvgbvgbvgbvgbvgbvgbvgbvgbvgb
bMMbMMbxbxbvgbvgbvgbvgbvbMMbMMbxbxbvgbvgbvbMMbMMbxbxbxbxbxbxbxbbvgbvgbvgbvgbbMMbMMbxbxbvgbvgbvbMMbxbvgbvgbbbbv
gbvgbvgbvgbvgbvbMMbMMbxbxbvgbvgbvgbvgbvgbbbMMbMMbxbxbvgbvgbvgbvgbvgbvgbvgbvgbvgbvgbMMbvgbvgbvgbvgbbbvgbvgbvgbb
MMbMMbxbx
```

## Times (elapsed, from the `#D` line and the `Epoch` column)

| | median | range |
|---|---|---|
| GID step start → next GID step start (one cycle) | 784 s (13 min) | 95 s – 2.7 h (the long ones span a map/XFNTR block) |
| GID step start → next MCA step start | 419 s | 413 s – 2.4 h |
| MCA step start → next GID step start | 365 s | 139 s – 1.7 h |
| point to point inside a GID scan | 14 s | |
| point to point inside an MCA scan | 17 s | |

The first MCA scan is at 0 h of the alternating stretch, the last GID step at 62.4 h, the last scan at 62.7 h.

## Detector angle, energy, time columns

- **Det_Th in the GID steps:** fixed within each scan (`ih` is scanned, not Det_Th). Across the 86 GID
  steps of the alternating stretch, 73 share one Det_Th, 10 share a second, and 3 have values of their own.
  The `dth` maps scan Det_Th as a column.
- **MCA:** single element only (no `#@CHANNEL`), 4096 channels per spectrum. Per-point MCA files were found
  for 101 of the 107 MCA scans. Most hold **21 spectra** (67 files) or 16 (27 files): fewer than the
  scan's 25 points. Not traced; the Dynamics tab should not assume one spectrum per SPEC point.
- **`#Energy`:** not in the SPEC scan headers. It is in every per-point MCA block (the one-element block
  skeleton in `docs/studies/detector_inventory/skeletons.md`). The SPEC header gives the wavelength (`#W`).
- **Time columns:** every scan's `#L` has `Epoch` and `Seconds`, and every scan has a `#D` line. Per-point
  clock times are therefore available for both GID and MCA points.
- **`#L`:** every scan has the same counters, but in a different order.
  - The scanned motors come first: `In_Ht` in the steps, `Det_Th` in the maps, `Sample_H Out_Ht` in the
    alignments, and none before `H K L` in the XFNTR scans.
  - The **last column is the scan's own detector**: `Pilatus` in the GID scans (and alignments), `Vortex`
    in the MCA and XFNTR scans.
  - This holds for all 444 scans with an `#L` line: 339 end in `Pilatus`, 105 in `Vortex`. Together with
    `#B0` against `#V`, it tells the kinds apart.

## Header skeletons

Every number is `<n>`, file-name digits are `<n>`, and the contents of `#D` and `#C` are removed. Motor and
counter names are the beamline's. `#P<n>` lines hold motor names; the bare `#` line after each holds their
values.

### GID step: `ascan ih`, zero range, 26 frames

```
#S <n>  ascan  ih <n> <n>  <n> <n>
#D <removed>
#T <n>  (Seconds)
#G<n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n>
#G<n> <n>
#G<n> <n>
#Q <n> <n> <n>
#P<n> Chi      In_Ht    In_Rot   Sample_H Det_Th   Out_Ht   Out_Rot  Two_Thet
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> Phi      Sample_T MONOT    Theta    MONO_Y   Jack_D   Jack_U   Base_XT 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> an_Sam_H Sample_X Tilt     S4T      S4B      XOut_Rot XOut_Ht  S0T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S0B      S0L      S0R      S1T      S1B      S1L      S1R      S2T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S2B      S2L      S2R      S3T      S3B      S3L      S3R      Absorber
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> X_Pinhol Y_Pinhol Mir1Y    Mir2Y    Mir1_Pi  Mir2_Pi  MIR_ST   MIR_SB  
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> MIR_SR   MIR_SL   MIR_HSiz MIR_HCen en       MIR_VSiz MIR_VCen S4L     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S4R      S5L      S5R      S6_GAP   S6_CEN   Out_Th   CCD_SHY  CCD_SHX 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S7T      S7B      S7L      S7R      CCD_X    CCD_Y    HHRM_1R  HHRM_2R 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> HHRM_1Y  HHRM_2Y  HHRM_X   
#    <n> <n> <n> 
#W Wavelength  <n>
#M Monc Gain <n> uA/V
#A Absorber <n>
#B<n> <n>_SCAN-<n>_<n>.tif
#B<n>  <n> <n> <n> <n> 
#N <n>
#L In_Ht  H  K  L   Epoch  Monb  Monp  Pil300K  Vortex  Apex2  YAP  Pilatus1M  Mond  PSD Seconds  Monc  Pilatus
```

### MCA step: `ascan ih`, zero range, 25 points

```
#S <n>  ascan  ih <n> <n>  <n> <n>
#D <removed>
#T <n>  (Seconds)
#G<n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n>
#G<n> <n>
#G<n> <n>
#Q <n> <n> <n>
#P<n> Chi      In_Ht    In_Rot   Sample_H Det_Th   Out_Ht   Out_Rot  Two_Thet
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> Phi      Sample_T MONOT    Theta    MONO_Y   Jack_D   Jack_U   Base_XT 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> an_Sam_H Sample_X Tilt     S4T      S4B      XOut_Rot XOut_Ht  S0T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S0B      S0L      S0R      S1T      S1B      S1L      S1R      S2T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S2B      S2L      S2R      S3T      S3B      S3L      S3R      Absorber
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> X_Pinhol Y_Pinhol Mir1Y    Mir2Y    Mir1_Pi  Mir2_Pi  MIR_ST   MIR_SB  
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> MIR_SR   MIR_SL   MIR_HSiz MIR_HCen en       MIR_VSiz MIR_VCen S4L     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S4R      S5L      S5R      S6_GAP   S6_CEN   Out_Th   CCD_SHY  CCD_SHX 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S7T      S7B      S7L      S7R      CCD_X    CCD_Y    HHRM_1R  HHRM_2R 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> HHRM_1Y  HHRM_2Y  HHRM_X   
#    <n> <n> <n> 
#W Wavelength  <n>
#M Monc Gain <n> uA/V
#A Absorber <n>
#V <n>_<n>_mca
#N <n>
#L In_Ht  H  K  L   Epoch  Monb  Monp  Pil300K  Apex2  YAP  Pilatus  Pilatus1M  Mond  PSD Seconds  Monc  Vortex
```

### GID map: `ascan dth`

```
#S <n>  ascan  dth <n> <n>  <n> <n>
#D <removed>
#T <n>  (Seconds)
#G<n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n>
#G<n> <n>
#G<n> <n>
#Q <n> <n> <n>
#P<n> Chi      In_Ht    In_Rot   Sample_H Det_Th   Out_Ht   Out_Rot  Two_Thet
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> Phi      Sample_T MONOT    Theta    MONO_Y   Jack_D   Jack_U   Base_XT 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> an_Sam_H Sample_X Tilt     S4T      S4B      XOut_Rot XOut_Ht  S0T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S0B      S0L      S0R      S1T      S1B      S1L      S1R      S2T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S2B      S2L      S2R      S3T      S3B      S3L      S3R      Absorber
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> X_Pinhol Y_Pinhol Mir1Y    Mir2Y    Mir1_Pi  Mir2_Pi  MIR_ST   MIR_SB  
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> MIR_SR   MIR_SL   MIR_HSiz MIR_HCen en       MIR_VSiz MIR_VCen S4L     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S4R      S5L      S5R      S6_GAP   S6_CEN   Out_Th   CCD_SHY  CCD_SHX 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S7T      S7B      S7L      S7R      CCD_X    CCD_Y    HHRM_1R  HHRM_2R 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> HHRM_1Y  HHRM_2Y  HHRM_X   
#    <n> <n> <n> 
#W Wavelength  <n>
#M Monc Gain <n> uA/V
#A Absorber <n>
#B<n> <n>_SCAN-<n>_<n>.tif
#B<n>  <n> <n> <n> <n> 
#N <n>
#L Det_Th  H  K  L   Epoch  Monb  Monp  Pil300K  Vortex  Apex2  YAP  Pilatus1M  Mond  PSD Seconds  Monc  Pilatus
```

### XFNTR: `hklscan` with `#V`

```
#S <n>  hklscan  <n> <n>  <n> <n>  <n> <n>  <n> <n>
#D <removed>
#T <n>  (Seconds)
#G<n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n>
#G<n> <n>
#G<n> <n>
#Q <n> <n> <n>
#P<n> Chi      In_Ht    In_Rot   Sample_H Det_Th   Out_Ht   Out_Rot  Two_Thet
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> Phi      Sample_T MONOT    Theta    MONO_Y   Jack_D   Jack_U   Base_XT 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> an_Sam_H Sample_X Tilt     S4T      S4B      XOut_Rot XOut_Ht  S0T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S0B      S0L      S0R      S1T      S1B      S1L      S1R      S2T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S2B      S2L      S2R      S3T      S3B      S3L      S3R      Absorber
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> X_Pinhol Y_Pinhol Mir1Y    Mir2Y    Mir1_Pi  Mir2_Pi  MIR_ST   MIR_SB  
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> MIR_SR   MIR_SL   MIR_HSiz MIR_HCen en       MIR_VSiz MIR_VCen S4L     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S4R      S5L      S5R      S6_GAP   S6_CEN   Out_Th   CCD_SHY  CCD_SHX 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S7T      S7B      S7L      S7R      CCD_X    CCD_Y    HHRM_1R  HHRM_2R 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> HHRM_1Y  HHRM_2Y  HHRM_X   
#    <n> <n> <n> 
#W Wavelength  <n>
#M Monc Gain <n> uA/V
#A Absorber <n>
#V <n>_<n>_mca
#N <n>
#L H  K  L   Epoch  Monb  Monp  Pil300K  Apex2  YAP  Pilatus  Pilatus1M  Mond  PSD Seconds  Monc  Vortex
#C <removed>
```

### Alignment between steps: `a2scan sh ... oh ...`, Det_Th 0

```
#S <n>  a2scan  sh <n> <n>  oh <n> <n>  <n> <n>
#D <removed>
#T <n>  (Seconds)
#G<n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n> <n>
#G<n> <n>
#G<n> <n>
#Q <n> <n> <n>
#P<n> Chi      In_Ht    In_Rot   Sample_H Det_Th   Out_Ht   Out_Rot  Two_Thet
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> Phi      Sample_T MONOT    Theta    MONO_Y   Jack_D   Jack_U   Base_XT 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> an_Sam_H Sample_X Tilt     S4T      S4B      XOut_Rot XOut_Ht  S0T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S0B      S0L      S0R      S1T      S1B      S1L      S1R      S2T     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S2B      S2L      S2R      S3T      S3B      S3L      S3R      Absorber
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> X_Pinhol Y_Pinhol Mir1Y    Mir2Y    Mir1_Pi  Mir2_Pi  MIR_ST   MIR_SB  
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> MIR_SR   MIR_SL   MIR_HSiz MIR_HCen en       MIR_VSiz MIR_VCen S4L     
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S4R      S5L      S5R      S6_GAP   S6_CEN   Out_Th   CCD_SHY  CCD_SHX 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> S7T      S7B      S7L      S7R      CCD_X    CCD_Y    HHRM_1R  HHRM_2R 
#    <n> <n> <n> <n> <n> <n> <n> <n>
#P<n> HHRM_1Y  HHRM_2Y  HHRM_X   
#    <n> <n> <n> 
#W Wavelength  <n>
#M Monc Gain <n> uA/V
#A Absorber <n>
#B<n> <n>_SCAN-<n>_<n>.tif
#B<n>  <n> <n> <n> <n> 
#N <n>
#L Sample_H  Out_Ht  H  K  L   Epoch  Monb  Monp  Pil300K  Vortex  Apex2  YAP  Pilatus1M  Mond  PSD Seconds  Monc  Pilatus
#C <removed>
```

## What #206's synthetic run should copy

- A GID-only phase first: GID steps and Det_Th maps.
- Then cycles of an MCA step (25 spectra × 15 s, single element, 4096 channels) and a GID step (26 frames
  × 15 s, fixed Det_Th, 487 × 195), one every ~13 min, with each point's `Epoch`.
- About every 5–10 cycles, a block of 4 Det_Th scans (two patched maps) and 2 XFNTR `hklscan`s, lasting up
  to ~2.5 h, which leaves a gap in the GID and MCA time series.
- The run ends with such a block.
- Alignment scans at Det_Th 0 between all of these, which the tab skips.
- Per-point MCA files that may hold fewer spectra than the scan's points.
