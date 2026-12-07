# GID defaults (#483): the response 'beam' and the distance calibrated per set, against a known truth

gidder, 2026-12-06. Since #483 the GID patch uses the response **'beam'** (one light profile R(x) along the
beam axis, shared by all frames) and the S4–detector distance **calibrated per set** (`gid.set_distance`:
the first Qz level whose single frames calibrate reliably, with the light each column received divided out,
`gid.calibrate_level`). Before, it used 'fit' (one factor per column) and the header's distance. The owner
chose both on 2026-12-06. This study measures them against a known truth, and on the public NX data.
**Measured** on synthetic sets and NX school 11 + 12, and on the owner's private GID sets (summary values
only, in their own section and `private_survey.csv`).

![the study](defaults_483.png)

## How each number is made

The geometry and the calibration are drawn step by step in `docs/figures/pinhole/`:

- **case 9:** how the distance sets each column's 2θ, and how single frames calibrate it;
- **case 10:** the light a narrow beam puts on the footprint point each column sees;
- **case 11:** how that light pulls the single frames' peaks, so that the frames agree at a wrong distance,
  and how dividing the light out removes it.

**Synthetic data** (`tests/synthetic/gid_pinhole.py`): two Qz levels of 41 Poisson frames each, NX 11 + 12's
layout. The frames are drawn at the true 271 mm. The header says 271, 266 or 276 mm (`header_dp`). Two lights:
- uniform light;
- NX 11's beam profile (`NX_BEAM`: centre 5.7 mm, 40 mm FWHM along the beam). The generator puts it on each
  column's footprint point from its own flat geometry (`beam_axis_points`), not from the reader's mapping.
  The two agree within 0.1 mm (`tests/test_synthetic_gid_pinhole.py`).

There are 10 sets per condition and the same seeds for every combination. The truth is the generator's map,
binned as the reader bins it (`binned_map`) with one scale divided out; the true join is 1.25.

**The five combinations:** 'fit' with the header (the old defaults), 'fit' calibrated, 'beam' with the header,
'beam' calibrated from the frames as they are (#483's first draft), and 'beam' calibrated with the light
divided out (now).

**What is scored** (every number below is a cell of `conditions.csv`; each set is a row of `synthetic.csv`):
- the distance used minus 271 mm, with its stated error;
- the strong rod's centre (15.45°) minus the truth's, in the patch's σ;
- the join factor over 1.25;
- the pull SD of the map summed over β (the horizon band, β −0.1° to 2°, and all β). The sum's σ is the one
  the reader gives a sum of cells (`gid.summed_error` with the map's error parts, #448). With nothing wrong
  (uniform light, the header right, 'fit') it is 1.02.

## Results

| condition | the old defaults ('fit', header) | 'beam', calibrated as they are | now ('beam', calibrated, light divided out) |
|---|---|---|---|
| distance − 271 mm, uniform light | 0 / −5 / +5 (the header) | median −0.10 to −0.03 mm | median −0.06 to −0.00 mm, RMS 0.19–0.27 mm |
| distance − 271 mm, NX beam | 0 / −5 / +5 | **median −3.12 to −2.80 mm**, none of 30 within 1σ | median −0.07 to +0.20 mm, RMS 0.23–0.48 mm |
| rod centre, header ±5 mm off | median 10.3 to 15.2σ off | NX beam: 8.9 to 10.3σ off | median −0.80 to +0.43σ |
| profile pull SD (horizon), NX beam | 1.30 / 1.83 / 2.31 | 1.53–1.66 | 1.05–1.08 |
| join − 1.25, uniform light | +0.32 / +0.46 / −0.75 % | −0.25 to +0.11 % | −0.28 to +0.10 % (SE 0.17–0.24 %) |
| join − 1.25, NX beam | −3.98 / −2.89 / −3.91 % | −2.62 to −2.26 % | **−2.52 to −2.34 %** (SE 0.13–0.15 %) |

The cells read header 271 / 266 / 276 mm where three values are given, and the range over the three
otherwise.

- **A wrong header** was the largest error of the old defaults: the rods sat 10–16σ from the truth and the
  profile's pull SD was 1.7–2.3. The calibration removes it, under both lights.
- **The frames as they are** calibrate about 3 mm short under the NX beam, whatever the header, with errors
  of 0.2–0.4 mm (pulls −10.5 to −12.1). The map is then nearly as wrong as with the header 5 mm off: the rod
  sits 9–10σ away. Dividing the light out finds 271 mm. With uniform light it changes nothing measurable.
- **'beam' against 'fit' under the NX beam:** at the right distance the profile's pull SD is 1.05–1.08
  with 'beam', against 1.30–1.32 with 'fit' (all β: 1.01–1.15 against 1.89–1.97). With uniform light both read 1.01–1.06.
- **The join's errors** are closer to honest with 'beam': under uniform light its pull SD is 1.07–1.55,
  against 1.37–2.41 with 'fit' (one 'fit' cell, header 276 uncalibrated, reads 0.66).

## What is not right yet

- **The join under a narrow beam is biased** by −2.3 to −2.5 % at the new defaults, and its error bars cover
  the truth in no set. With 'fit' it was −2.9 to −4.1 %. Uniform light shows no bias, so the narrow
  beam causes it. A likely cause: each level's R(x) is normalised over the stretch of the beam axis it lights,
  which differs between levels. Followed up in #489.
- **The calibration's error is too small in one condition:** with the header 5 mm short under the NX beam, the
  pull SD of the distance is 1.49, and 3 of 10 sets fall within 1σ (RMS 0.48 mm against stated errors of
  0.23–0.44 mm). In the other five conditions the pull SD is 0.73–1.03, with 8 or 9 of 10 within 1σ. The light
  is refitted at the calibrated distance when that lands more than 0.5 mm from the header
  (`gid.REFIT_LIGHT_MM`); that did not change this condition (it moves NX by 0.02 mm). The error is still
  small next to the 5 mm it corrects. Followed up in #490.
- **No reference on real data is independent of 'beam'.** The single frames with the light divided out share
  'beam''s R(x). The frames as they are carry the light's pull (case 11). Panel (f) shows both.

## Public NX 11 + 12 (no truth)

From `nx.csv`:

| combination | distance used | join (middle / low Qz) | patched peak − single frames, light divided out / as they are |
|---|---|---|---|
| 'fit', header (before) | 271.0 mm | 1.0864 ± 0.0136 | 1.47σ / 1.57σ |
| 'fit', calibrated | 265.9 ± 1.2 mm | 1.0839 ± 0.0135 | −0.11σ / −0.03σ |
| 'beam', header | 271.0 mm | 1.1616 ± 0.0147 | 1.41σ / 1.50σ |
| 'beam', calibrated as they are | 265.8 ± 1.1 mm | 1.1612 ± 0.0146 | 0.16σ / 0.24σ |
| **'beam', calibrated (now)** | **265.9 ± 1.2 mm** | **1.1623 ± 0.0146** | −0.16σ / −0.08σ |

- **The response moves the join, not the distance.** Changing the distance moves it by 0.003 at most;
  changing the response moves it by 0.075.
- **The calibrated distance puts the patched peak on the single frames,** within 0.2σ against about 1.5σ at
  the header.
- **Dividing the light out moves NX's distance by 0.1 mm only,** so NX's short distance is not this bias.
- **Cost:** the first patch of a new selection takes about 11 s longer for the calibration (12.4 s against
  0.9 s); it is kept after.

## The private survey (summary values only)

The GID method survey (`tests/tools/gid_method_survey.py`, C60's tool) was rerun on the owner's PC at the
code of the #483 push (`ee59dade`'s survey and `lss_core`), over the same 286 Qz levels (189 sets with a
level, 17 beamtimes). Each level is calibrated as the reader now does (`gid.calibrate_level`) and, in the same
run, as the frames are (the `raw_` columns, which reproduce C60's 87 reliable levels within 0.6 mm). Every
number below is a row of `private_survey.csv`. No set, scan, file or date is named.

- **Reliable levels:** 91 of 286 with the light divided out, against 87 as the frames are. The level's 'beam'
  fit gave a light on 180 levels; the others are calibrated as they are.
- **Dividing the light out moves the distance up** on real data, as it does on the synthetic beam. On the 82
  levels reliable both ways, the median move is +1.3 mm (16–84 %: +0.2 to +2.5 mm), and 47 levels move by more
  than 1 mm. The median move is 1.3 times the stated error. The calibrated distance is now a median 268.9 mm
  (16–84 %: 264.8–271.8), against 267.2 mm (262.3–270.1) as the frames are. The header is 271 mm on every set.
- **Within a beamtime the distance is still not stable.** In the 7 beamtimes with at least 5 reliable levels
  the SD is 2.6–10.3 mm (median 3.1 mm), against 1.8–6.6 mm (median 3.6 mm) in 8 beamtimes as the frames are.
  One value per beamtime is still not to be stored.
- **The patched peak against the single frames** (each set's calibrated level, 85 sets): at the calibrated
  distance it lies within 2σ of the frames as they are in 89 % ('beam') and 91 % ('fit') of sets, against 67 %
  and 66 % at the header. Against the frames with the light divided out (a reference that shares R(x) with
  'beam'), 91 % and 92 %, against 81 % and 80 %. Within 1σ: 74 % and 82 % for 'beam' at the calibrated
  distance, by the two references.
- **Not like for like:** the patched / single-frame width ratio is 1.05 against the light-divided frames. C60
  gave 1.01 against the frames as they are, at older code. The run keeps no width of the frames as they are,
  so the two can't be separated here.

The private generator lives with the data (`sample_data/private/gid/`). The survey took 1 h 20 min in 12
processes.

## Regenerate

`python tests/tools/gid_defaults_483.py` (about 5 min at `--jobs 16`; `--seeds 3` for a quick look) writes
`synthetic.csv`, `conditions.csv`, `nx.csv` and `defaults_483.png` here. `--figure-only` redraws the figure
from the CSVs. The geometry figures: `python tests/tools/pinhole_figures.py --only 9 10 11`. The tests:
`tests/test_gid_defaults_483.py`, `tests/test_synthetic_gid_pinhole.py`. The run behind this page used
`lss_core` at `efb1e2a0` plus the uncommitted #483 fix round. Its commit is the one that adds this page.
