# Synthetic Pilatus 1M scans, calibrated on real frames (#338)

- **Date, who:** 2026-12-01, Reflection guy (data session on the owner's PC), for #338 (the owner asked for fake 1M
  frames to test on, as the real 2026 ones stay private).
- **Answer:** `tests/synthetic/pilatus1m.py` writes a SPEC file and 1M frames of the three kinds seen on real data:
  - `moving`: a still detector;
  - `following`: the 1M's stage follows the reflection;
  - `reversed`: the pre-2019 series, which moves the other way and sideways.

  Its widths, streak, background and spot-over-background range fall in the ranges measured on 72 real frames, on
  three seeds. It publishes the parameters only (`CALIBRATION`), never a pixel. The gaps follow the 1M's layout;
  the bad pixels are drawn from the seed.
- **Calibration bias:** the 7 × 7 second moments used on the real frames read a Gaussian's σ about 10 % low. So
  the inputs are set to match the *measured* widths, not taken from them directly.
- **What the reader does with them today** (test `tests/test_synthetic_pilatus1m.py`):
  - its 1M box follows the `moving` spot;
  - it misses the `following` and `reversed` spots, two strict xfails for the #238 fix.
- **Hand-off 12's runner on the run** (`tests/tools/pilatus1m_reflection.py`):

  | Kind | Clear frames | Measured / predicted |
  |---|---|---|
  | `moving` | 6 of 6 | 1.000 |
  | `following` | 1 of 9: the lagging first frame | — |
  | `reversed` | 0 of 12 | — |

  The runner counts only one frame per scan "at the edge" of its search. So a missed spot mostly shows as "not
  clear", which its revision (#330) may want to say.
- **What SPEC can't show:** whether the stage tracked. `PD1M_X` and `PD1M_Z` are written at the scan's start only, as
  on real files, so the kind lives in the truth (`Frame.tracking`), not in the file.
- **How it is known:**
  - the tests above;
  - the private measuring script `sample_data/private/p1m/measure_spots.py` (prints parameters only).
