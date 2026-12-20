# The GISAXS map left a detector's masked pixels in, and their NaN σ spread to the cells around them

- **Date, who:** 2026-12-19, the GUI lane (#840, the private GISAXS test failing with "the map is not finite where
  there are data").
- **What was wrong:** a Pilatus frame marks the pixels it has no count for with negative values: camserver's -2 (a
  PILATUS3's bad pixels) and the Pilatus 1M's -1 (its module gaps). `TwoDDetector` takes σ = √counts, which is NaN
  there. `lss_core.gisaxs.qmap` regridded every pixel, so each such pixel made σ NaN in every map cell whose
  triangle touched it. Their negative values also entered the data of those cells. The main window's Show GISAXS
  and the Experiment layout's GISAXS share `qmap`, so both had it.
- **How it is known:** the private test failed on 15 series in 4 of the owner's SPEC files (the PC runner, and a local
  run on the same data copy). One kind was a PILATUS3 frame with a single -2 pixel: 6 cells with a NaN σ in each
  map. The other was a Pilatus 1M frame: its gaps left most of the map's cells with a NaN σ.
- **The fix:** `qmap` leaves out every pixel whose value or σ is not finite, before the triangulation. The cells
  around such a pixel interpolate the pixels that are data, as the reflectivity boxes fill a masked pixel in from
  the others (#463). The weight matrix `W` keeps one column per pixel of the frame, empty for a masked one, so a
  cut's error stays exact over the pixels that are data. `cut`, `cut_covariance` and `band_moments` give such a pixel
  a variance of 0, since no weight reaches it. `remap` reuses a held triangulation only for a frame masked at the
  same pixels; another frame gets a map of its own. The frame that `qmap` was given is kept as it was given
  (`pixel_data`, `pixel_error`), so a page that shows the frame still shows the masked pixels.
- **A frame with no map to make** (the review): fewer than 3 pixels with data, or all of them on one line. A frame
  whose monitor read 0 has every pixel inf. `qmap` then gives every cell the fill, none inside the data and an empty
  `W`, instead of raising: a cut is the fill with a 0 error, and a track's band finds no pixel under that frame
  (`band_moments`' `no_pixel`, which the track's notes name). Before, such a frame gave NaN cells, and the track went
  on past it.
- **Tests:** `tests/test_gisaxs_masked.py`:
  - the map against scipy's `griddata` over the good pixels;
  - no masked value reaches a cell;
  - the cut's exact error over the good pixels;
  - `remap` with a frame masked elsewhere;
  - a frame with -2 and -1 pixels through `Experiment.gisaxs`, `gisaxs_cut` and `gisaxs_track`.

  `tests/test_gisaxs_core.py`'s goldens show that a frame with no masked pixel gives the same map, bit for bit.
- **Numbers that changed** (rule 1): only for frames with masked pixels. The cells around a masked pixel had a NaN σ,
  and data pulled down by the -1 or -2. They now hold the interpolation of the good pixels. Measured on the 15 failing
  series:
  - on the PILATUS3 frames, every other cell is unchanged to the bit;
  - on the 1M frames, at most 0.016 % of the other cells change, by rounding, at most one part in 10¹⁵ of the
    median pixel. There qhull's triangulation of the remaining pixels differs from the full one.

  The row is in `docs/OUTPUT_DECISIONS.md`, 2026-12-19.
