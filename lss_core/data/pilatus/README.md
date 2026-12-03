# PILATUS3 calibration files (DECTRIS)

Read by `lss_core/pilatus3.py` (#387). Indexed by detector serial in `detectors.json`.

**Public by the owner's ruling** (2026-12-02, on #394: "dectris stuff is public"). Only DECTRIS's files are
here: no frames from our runs.

## `dec1775/` — PILATUS3 200K, S/N 2-0325 (control PC dec1775)

Copied from the camserver installation on dec1775 on 2026-12-02 with `scp`, read only.

| Here | Source on dec1775 | Check |
|---|---|---|
| `ContinuousStandard_v1.1/ratecorr_vrf_m0p*_thr_0p*[_retrigger].dat` (70 files) | camserver's `ContinuousStandard_v1.1` rate-correction directory (the header's `Ratecorr_lut_directory`) | Copied unchanged. Its `vdel_table.dat` is left out: nothing reads it |
| `FF_p2-0325_E10000_T4500_vrf_m0p100.npz` | `FF_p2-0325_E10000_T4500_vrf_m0p100.tif` (the header's `Flat_field` for 4.5 keV frames) | The TIFF's float32 image (407 × 487, two modules and the 17-row gap) saved losslessly as `npz` (key `ff`), so that no `.tif` sits outside the sample folders (privacy guard). Source MD5 `546dfa9aa0316c7c19eea64a9fb6d1e1`, checked against `md5sum` on dec1775; SHA-256 of the float32 data in `detectors.json`, checked by `tests/test_pilatus3.py` |
| `detectors.json` → `camserver_mask_file_pixels` | `badpix_mask.tif` (int32, 1 at two pixels) | The two pixels written as coordinates instead of the 780 kB file. Source MD5 `a716e109bcf2c395e079f7c33cf05237` |

- **Frame rows:** the detector is read out as one module of 195 rows; frame row r is file row r + 212
  (`ff_row_offset`). Evidence: frame pixel (42, 376) is −2 in every frame and is the mask's file pixel
  (254, 376).
- **Not here yet:** the flat fields for the lower thresholds (3.6–4.0 keV frames name other `FF_*.tif` files).
  `pilatus3.flat_field` returns None for them.

## The 100K-A (PILATUS3 X 100K-A, 1000 µm)

A placeholder entry in `detectors.json` (`pending`). Owner, 2026-12-02: "include incomplete 100k-A in the
structure to be fleshed out later". Its folder will sit beside `dec1775/`, keyed by its serial.
