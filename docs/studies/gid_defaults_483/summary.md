# GID defaults (#483): the response 'beam' and the distance calibrated per set, against a known truth

gidder, 2026-12-06; 30 sets per condition since 2026-12-07 (#490); the join's light scale since 2026-12-07 (#489); the rods against their true centres, the map's cells on their bins' centres and the distance's error in a centre since 2026-12-07 (#501, #498); one light for the set since 2026-12-07
(#500). Since #483 the GID patch uses the response **'beam'** (one light profile R(x) along the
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

There are 30 sets per condition and the same seeds for every combination. Both levels have 41 frames; NX's
scan 12 stopped after 4, a layout the section on #500 draws. The truth is the generator's map,
binned as the reader bins it (`binned_map`) with one scale divided out; the true join is 1.25. The first run
had 10 sets per condition. In one condition its first 10 sets read a distance pull SD of 1.49, and its 30 read
1.01 (#490).

**The five combinations:** 'fit' with the header (the old defaults), 'fit' calibrated, 'beam' with the header,
'beam' calibrated from the frames as they are (#483's first draft), and 'beam' calibrated with the light
divided out (now).

**What is scored** (every number below is a cell of `conditions.csv`; each set is a row of `synthetic.csv`):
- the distance used minus 271 mm, with its stated error;
- the strong rod's centre minus its true centre (15.45°), in the patch's σ, and with the calibrated distance's
  error added (#498). Before #501 the reference was the same fit to the binned truth, which shared the cells'
  offset;
- the join factor over 1.25;
- the pull SD of the map summed over β (the horizon band, β −0.1° to 2°, and all β). The sum's σ is the one
  the reader gives a sum of cells (`gid.summed_error` with the map's error parts, #448). With nothing wrong
  (uniform light, the header right, 'fit') it is 1.03.

## Results

| condition | the old defaults ('fit', header) | 'beam', calibrated as they are | now ('beam', calibrated, light divided out) |
|---|---|---|---|
| distance − 271 mm, uniform light | 0 / −5 / +5 (the header) | median −0.06 to +0.02 mm | median −0.00 to +0.09 mm, RMS 0.21–0.34 mm |
| distance − 271 mm, NX beam | 0 / −5 / +5 | **median −3.02 to −2.97 mm**, none of 90 within 1σ | median +0.03 to +0.14 mm, RMS 0.26–0.32 mm |
| the distance's pull SD (its stated error's honesty) | — | uniform 1.28 / 0.85 / 1.58; NX beam 2.58 / 2.07 / 2.77 | uniform 1.02 / 0.67 / 1.14; NX beam 0.94 / 1.01 / 1.01 |
| rod centre, header ±5 mm off | median 14.8 to 16.6σ off | NX beam: 9.9 to 10.7σ off | median −0.42 to +0.00σ |
| strong rod within 2σ of its true centre (with the distance's error, #498) | 0.93–0.97 with the header right, 0 off | uniform 0.87–0.93; NX beam 0 | 0.83–1.00 (the weak rod 0.93–1.00) |
| profile pull SD (horizon), NX beam | 1.28 / 2.06 / 2.19 | 1.41–1.45 | 1.02–1.05 |
| join − 1.25, uniform light | +0.28 / +0.59 / −0.93 % | +0.14 to +0.17 % | +0.11 to +0.19 % (SE 0.07 %) |
| join − 1.25, NX beam | −3.99 / −2.69 / −4.03 % | −0.02 to +0.02 % | **+0.04 to +0.09 %** (SE 0.06–0.07 %) |

The cells read header 271 / 266 / 276 mm where three values are given, and the range over the three
otherwise.

- **A wrong header** was the largest error of the old defaults: the strong rod sat a median 14.8–16.6σ from the truth,
  and the profile's pull SD was 2.06–2.19. The calibration removes it, under both lights.
- **The frames as they are** calibrate about 3 mm short under the NX beam, whatever the header, with errors
  of 0.15–0.37 mm (median pulls −10.6 to −11.3). The map is then nearly as wrong as with the header 5 mm off:
  the rod sits about 10σ away. Dividing the light out finds 271 mm. With uniform light it changes nothing measurable.
- **The calibration's stated error is honest.** Under the NX beam the distance's pull SD is 0.94–1.01, with
  63–77 % of sets within 1σ. Under uniform light it is 0.67–1.14 (67–87 % within 1σ); the header-266 cell errs
  large. Nothing is missing from the error (#490, `calibration_490_summary.csv`, 30 sets per header under the
  NX beam):
  - **The light's noise:** the generator's own light, which needs no estimate, scatters more, not less. Its SD
    is 0.27–0.38 mm against the reader's 0.26–0.33 mm, and its pull SD is 1.02 / 1.28 / 1.27 against
    0.94 / 1.01 / 1.01.
  - **The single refit:** refitting the light until the distance stops moving gives the same pull SD
    (0.83 / 1.02 / 1.01).
  - **The peak window:** placing it at the truth's rod changes nothing (1.08 / 1.27 / 1.25 against the found
    peak's 1.02 / 1.28 / 1.27, both with the drawn light).

  Why the drawn light reads 1.27 with the header off is not known. The reader never uses it.
- **'beam' against 'fit' under the NX beam:** at the right distance (the header right, or calibrated) the
  profile's pull SD is 1.02–1.05 with 'beam', against 1.28–1.29 with 'fit' (all β: 1.02–1.05 against
  1.90–1.91). With uniform light both read 1.02–1.05.
- **The join is unbiased with 'beam' since #489** (2026-12-07). The second level's R(x) is matched to the
  first level's over the stretch of the beam axis both light, less two bins at each end
  (`pinhole.common_beam_stretch`, `shared_light`). Before, each level's R(x) had mean 1 over its own
  stretch. The stretches differ, so under the NX beam the join read −2.45 to −2.42 % (SE 0.10–0.11 %), no set
  within its error. Now it reads −0.03 to +0.04 %, 73–90 % within 1σ. Under uniform light it read −0.07 to
  −0.04 % and now reads −0.06 to +0.05 %. 'fit' is unchanged: −2.7 to −4.0 % under the NX beam. It is not
  the default.
  - **The patched map does not change.** The join absorbed the scale before and does now; only the factor
    moves (NX: the map and its σ agree to 1e-15).
  - **Matched over the whole shared stretch,** a header 5 mm long left uncalibrated put the join +1.8 % off
    under uniform light. The calibrated defaults read +0.15 to +0.17 %. Without the two end bins, which few
    columns light, it reads −0.12 % and −0.06 to +0.05 % (the same seeds; the run without the margin,
    `BEAM_NORM_MARGIN_MM` 0, is not committed).
  - **Since #500** one light is fitted on both levels at once, and the join reads +0.04 to +0.09 % under the
    NX beam and +0.11 to +0.19 % under uniform light, 70–90 % within 1σ. The numbers above are #489's, each
    level with its own light (`beam_levels` 'each').
- **The join's stated error is now larger than its scatter** with 'beam': its pull SD is 0.74–0.79 under
  uniform light and 0.58–0.77 under the NX beam (0.78–0.84 and 0.58–0.80 before #500). Before #489 it read 1.16–1.41 and 0.89–1.17, when the
  factor also carried each level's own normalisation. The error is for the map's σ, and the map did not
  change. With 'fit' it reads 1.60–2.27 under uniform light (one cell, header 276 uncalibrated, 0.84).
- **A rod's centre now lies at the truth, within its σ** (#501, #498, 2026-12-07; `centres_498_summary.csv`,
  90 sets per row, both rods, both lights):
  - **The cells' offset (#501):** a cell's ΣN/ΣW is the intensity at its pixels' mean 2θ, which sat off the
    bin's centre (Det_Th steps of 0.1° are 2.75 bins). At the exact distance every rod read 0.0022–0.0024°
    low, within 2σ of its true centre in 0–18 % of sets. With the values moved onto the centres: 90–97 %,
    pull SD 0.91–1.14, the mean error −0.00015 to +0.00009° (0.1–0.3 of the fit's σ).
  - **The distance's error (#498):** at the calibrated distance the fit's σ alone held 79–94 %. With
    |∂2θ/∂D|·σ_D added (`gid.centre_distance_error`) it holds 91–98 %, pull SD 0.78–1.17. Per header
    (`conditions.csv`, `rod1_within_2sigma_total`) the strong rod reads 0.83–1.00 and the weak one 0.93–1.00.
  - **What else moved:** the profile's pull SD at the defaults, 1.03–1.08 → 1.02–1.05. The join and the
    distance did not move: the cells move with the slope of the intensity, not its scale.

## One light for the set (#500)

NX's scan 12 (`dth 14 18 40`) stopped after 4 frames, at Det_Th 14.0–14.3°. Fitted on its own, a level of 4 frames
cannot tell its light from its scattering, since 4 frames barely move its columns along the beam axis. Its R(x)
then takes up the scattering, and the join takes up the rest. Every level sees the same beam on the same
footprint, so the patch now fits one R(x) on all levels at once, each level with its own S(2θ)
(`pinhole.shared_beam`, `GIDParams.beam_levels` 'shared'). `tests/tools/gid_shared_light_500.py` draws the sets
above in NX's layout (`gp.NX_STOPPED`) and in the full one, 30 sets per light and header
(`shared_light_500_summary.csv`):

| layout, light | join − 1.25, each level its own light | join − 1.25, one light | within 1σ, own / one |
|---|---|---|---|
| NX's (level 2: 4 frames), uniform | +7.8 to +9.7 % | −1.5 to −1.2 % | 3–10 % / 37–47 % |
| NX's, NX beam | +31.4 to +31.8 % | −1.5 to −0.8 % | 0 % / 40–50 % |
| full (41 frames each), uniform | −0.06 to +0.05 % | +0.11 to +0.19 % | 70–87 % / 70–80 % |
| full, NX beam | −0.03 to +0.04 % | +0.04 to +0.09 % | 73–90 % / 77–90 % |

The ranges run over the three headers, at the calibrated distance (the default). The SE is 0.8–1.3 % with each
level's own light on NX's layout, and 0.06–0.27 % otherwise.

- **NX's layout reproduces NX's two lights.** With each level's own light, R2/R1's rms about its median over the
  stretch both levels light is 0.21–0.27 on NX's layout and 0.04–0.05 on the full one, where the truth's is flat.
  On NX it is 0.20 (`nx_light_500.csv`). The stretch dependence of NX's join (#489, `nx_light_margins.csv`) is
  the same effect.
- **Not the blur of S4.** A column accepts 0.46 mm (level 1) and 0.52 mm (level 2) rms of the beam axis through
  S4 (full widths 2.1 and 2.4 mm). That blur changes R2/R1 of NX's 33 mm beam by 0.05 % at most, so the
  generator's light needs no such term.
- **What one light leaves:**
  - A level of 4 frames still joins about 1 % low; without noise −0.8 % under NX's beam (the test) and −1.0 % in
    uniform light, against its stated 1.2 %.
  - Its pull SD is 1.02–1.42, so its error covers less than it should: 37–50 % of sets within 1σ.
  - The profiles' pull SD is 1.08–1.11 either way.
  - On the full layout the join moves by +0.04 to +0.20 % (the same seeds, SE 0.07 %).
  - With the header 5 mm long and left uncalibrated, the join reads +1.61 % under uniform light and +0.94 %
    under NX's beam (`conditions.csv`, 'beam', header 276), against −0.12 % and −0.09 % with each level's own
    light. At a wrong distance one light cannot match both levels' columns. The default calibrates the
    distance.
- **NX's join:** 1.2038 ± 0.0151 → 1.1569 ± 0.0146. Level 2's frames-agree χ²/dof (panel f) is now 2.52, against
  1.13 with its own light, which fitted its 4 frames by taking up their scattering.

## What is not right yet

- **A level of few frames:** with one light (#500, above) it still joins about 1 % low, and its error covers
  37–50 % of sets within 1σ. NX's two levels' own lights (`nx_light.csv`, `nx_light_margins.csv`) differed in
  shape, and the join depended on the stretch they were matched over. That was level 2's 4 frames, not the
  light.
- **What #501 and #498 leave:**
  - **The move onto the centres is exact for a straight intensity.** At a rod's top about o²/2 · I'' is left;
    without noise the rods are fitted within 0.0003° of their true centres (`tests/test_gid_centres_501.py`).
  - **The noise the move takes from the neighbours is not in σ:** 0.2 % of a cell's variance (median on NX,
    `nx_centres_501.csv`).
  - **The distance's error is added to a fitted in-plane centre only:** the window's Fit peaks on an H cut
    and `GIDResult.distance_error`. It is not in the map's cells, nor in the workbook's Fits sheet.
  - **Under the NX beam with the header right,** the calibrated strong rod still reads −0.62σ (median), and
    lies within 2σ in 83 % of sets with the distance's error.
- **No reference on real data is independent of 'beam'.** The single frames with the light divided out share
  'beam''s R(x). The frames as they are carry the light's pull (case 11). Panel (f) shows both.

## Public NX 11 + 12 (no truth)

From `nx.csv`:

| combination | distance used | join (middle / low Qz) | patched peak − single frames, light divided out / as they are |
|---|---|---|---|
| 'fit', header (before) | 271.0 mm | 1.0864 ± 0.0136 | 0.97σ / 1.06σ |
| 'fit', calibrated | 265.9 ± 1.2 mm | 1.0839 ± 0.0135 | −0.03σ / +0.05σ |
| 'beam', header | 271.0 mm | 1.1583 ± 0.0147 | 0.90σ / 0.99σ |
| 'beam', calibrated as they are | 265.8 ± 1.1 mm | 1.1584 ± 0.0146 | −0.05σ / +0.03σ |
| **'beam', calibrated (now)** | **265.9 ± 1.2 mm** | **1.1569 ± 0.0146** | −0.09σ / −0.01σ |

With each level's own light (before #500) the 'beam' rows read 1.1908, 1.1898 and 1.2038, and before #489
1.1616, 1.1612 and 1.1623. #489 moved only the factor, not the map. Before #501
the last column read 1.47 / 1.57, −0.11 / −0.03, 1.41 / 1.50, 0.16 / 0.24 and −0.16 / −0.08σ: part of what
read as the header's error was the cells' offset. The calibrated level's peak has a fit σ of 0.0036° and a
distance term of 0.0021° (`nx_centres_501.csv`).

- **NX's join moves +3.6 % with #489, where the synthetic sets read 2.4 % low.** On NX the join goes from
  1.1623 to 1.2038, and level 2's factor is 1.036 (`nx_light_margins.csv`). The synthetic sets read −2.45 to
  −2.42 % low and now read −0.03 to +0.04 %. NX's two levels light stretches whose mean light differs more,
  and their light differs in shape (#500). Over the whole shared stretch NX's factor is 1.024 (+2.4 %); with
  5 mm off each end it is 1.045 (+4.5 %). #500 takes the join to 1.1569: with one light for the set, level
  2's 4 frames no longer set a light of their own.

- **The response moves the join most.** Changing the response moves it by 0.072–0.075 (0.104–0.120 before
  #500). Changing the distance moves it by 0.003 with 'fit' and by 0.0015 at most with 'beam'.
- **The calibrated distance puts the patched peak on the single frames,** within 0.1σ against about 1σ at
  the header (1.4–1.6σ before #501).
- **Dividing the light out moves NX's distance by 0.1 mm only,** so NX's short distance is not this bias.
- **Cost:** the first patch of a new selection takes about 12 s longer for the calibration (14.2 s against
  2.5 s at the header, 'beam'); it is kept after.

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

`python tests/tools/gid_defaults_483.py` (30 sets per condition, about 17 min at `--jobs 16`; `--seeds 3` for a
quick look) writes `synthetic.csv`, `conditions.csv`, `nx.csv`, `nx_light.csv`, `nx_light_margins.csv` and
`defaults_483.png` here; `--nx-light-only` remakes the two NX light files alone, `--nx-only` all the NX files
and then the conditions and the figure from `synthetic.csv`. `--figure-only` makes `conditions.csv` and the
figure again from `synthetic.csv` and `nx.csv`.
`python tests/tools/gid_centres_498.py` (about 8 min at `--jobs 16`) writes `centres_498.csv`,
`centres_498_summary.csv` and `nx_centres_501.csv` (`--nx-only`: NX alone, about two minutes).
`python tests/tools/gid_shared_light_500.py` (about 26 min at `--jobs 16`) writes `shared_light_500.csv`,
`shared_light_500_summary.csv` and `nx_light_500.csv` (`--nx-only`: NX alone, about half a minute).
`python tests/tools/gid_calibration_490.py` (about 13 min at `--jobs 12`) writes `calibration_490.csv` and
`calibration_490_summary.csv`. The geometry figures: `python tests/tools/pinhole_figures.py --only 9 10 11`.
The tests: `tests/test_gid_defaults_483.py` (its slow test checks the calibration's coverage on 12 sets),
`tests/test_synthetic_gid_pinhole.py`. The 30-set runs (2026-12-07) used `lss_core` and the generator at
`3d095389`, the #483 push, unchanged at `afb82de7`; `defaults_483.py`'s products since #489 add #489's
change (its commit) to that code, and those of 2026-12-07 since #501 (the synthetic, conditions and NX files,
`centres_498*.csv`) are at `f7e054c2` with #501 and #498's change (its commit). Since #500 the synthetic,
conditions and NX files and the figure, and `shared_light_500*.csv` and `nx_light_500.csv`, are at
`a2fbc28d` with #500's change (its commit). `centres_498*.csv` and `nx_centres_501.csv` stay at #501's: one
light moves none of their coverages by more than 0.05 (the tool rerun at #500, not committed). The first run, 10 sets, used `efb1e2a0` plus the uncommitted #483 fix
round.
