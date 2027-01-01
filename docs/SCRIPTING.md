# Scripting the reduction

The `lss_core` package reads SPEC files and images and reduces them
without the window and without Qt. It is the same code the window uses,
so a script gives the same numbers as the GUI. For reflectivity this is
checked byte for byte against files saved by the window
(`tests/test_api.py`).

Run scripts from the repository folder, or put that folder on `sys.path`.

## Reflectivity

```python
from lss_core.experiment import Experiment

exp = Experiment('sample_data/NX_school/2026sep/20260923')
result = exp.reflectivity([6, 7, 8, 9])
result.save('dppc')                     # dppc_ref.txt and dppc_rrf.txt
```

Options, with the window's defaults for Pilatus data:

| Option | Default | Window control |
|---|---|---|
| `slit=(21, 11)` | 21 × 11 pixels | Slit |
| `bg_offset=0.5` | degrees | BG offset |
| `direction='H'` | `'H'` or `'V'` | BG direction |
| `qc=0.0217` | Å⁻¹ | Qc |
| `qoff=0.0` | Å⁻¹, R/R_F only | Qoff |
| `norm_factor=None` | extra division | Norm. factor box |
| `rrf=True` | also compute R/R_F | R/RF box |
| `drops={0: [-1], 2: [0, -1]}` | none | "Drop" in the patch dialog, per join |
| `merge_repeats=False` | | "Merge" in the identical-scans dialog |
| `low_qz_slit=False` | | Low Qz Corr. |
| `merge=[[2, 3]]` | | groups merged in the identical-scans dialog |
| `points={7: [0, 1, 3]}` | all points | frames selected in the image list |
| `mask=[(7, 3), (8, 0)]` | none | dropped points kept in the workbook (F92; `lss_core.masks`) |
| `roi_bad_pixel_factor=10` | none | the Reflectivity tab's "Bad Pixel Correction fac": a bad-pixel pass over the ROI's three boxes (F95 B3, C62; off by default) |
| `between_scans=True` | off | an extra step error between two joined scans, for what changes on the sample or beam between them (DATA_NEEDS 17c, `patching.BETWEEN_SCANS_SPLIT`, by whether the sample moved, Sample_X or Tilt, #375): moved with the slope changed across the join (`joinchecks.slope_flagged`), 3.3 % at 0.05–0.25 once the overlap points are a minute or more apart and 12 % above 0.25; moved otherwise, 0.80 % and 5.6 %; not moved, none below 0.25 and 5.6 % above; none below Qz 0.05; headers without the motors count as moved. Into each factor's error, so the error column and `covariance()` carry it; the values stay put to about 1e-4 of R (exactly with one stepped join, #422); joint patch only; or a table (`{'moved': rows, 'still': rows}` and optionally `'moved_slope': rows`, or rows for every join as `patching.BETWEEN_SCANS_17C`); off by default |
| `bad_pixel_iterations=0`, `bad_pixel_factor=1` | | BPC iterations, factor |

`result` holds the per-scan points (`per_scan`, columns Qz, net signal,
error, signal, signal error, background 1, background 2), the scan order,
the patched curve before normalisation, `ref`, `rrf`, and the frames whose
beam was more than 2 pixels from its recorded position (`beam_offsets`),
and the point number of each per-scan row (`points`) with the masked
points left out (`masked`).

The Qz resolution of the run (#864, the owner 2026-12-22: "Add per-run median"): the median σ_Q of the Qres and
Qoff joint fit over the first scan of every reflectivity series that crosses the edge, as the window shows it:

```python
run = exp.qres_run()                    # qc= (water's), subphase=, progress=; and reflectivity's options
print(run.summary(10.0))                # the median at 10 keV, its quartiles, FWHM and angle spread, the counts
m = run.at(10.0)                        # EnergyMedian: sigma_q, sigma_q_q1, sigma_q_q3, fwhm, sigma_alpha_urad, n_read
run.edges                               # EdgeWidth per edge: scan, energy_kev, sigma_q, read, flags, error
run.as_dict()                           # what the window keeps in the workbook's Settings (section qres_run)
```

Each edge is reduced alone (`output='averaged'`: only its own curve is read) and fitted without the bootstrap; an
edge whose fit reads no width, a width below `qres_run.FLOOR` (1e-4, the studies' floor), or that cannot be reduced,
is counted and left out of the median. The edges are kept
between calls in the process (`lss_core.qres_run.clear_cache()` forgets them), so a growing file is fitted only where
it gained an edge.

Dropped points as a mask over raw points (F92, 2026-11-24):

```python
from lss_core import masks, reflectivity as refl
from lss_core.workbook import Workbook
r = exp.reflectivity([6, 7, 8, 9])
removed, origins = refl.drop_points(r.per_scan, r.order, r.points, {1: [-1]})   # typed drops -> (scan, point)
wb = Workbook('20260923_reader.xlsx')
m = masks.load(wb).add(removed)                 # the mask kept in the workbook's Settings sheet
masks.save(wb, m); wb.save()
r = exp.reflectivity([6, 7, 8, 9], mask=m)      # the points left out from the start
masks.save(wb, m.restore_all()); wb.save()      # "Restore all"
```

`origins` is the (scan, point) of each row of the patched curve: every row
sits at one raw point's Qz.

One reader writes a workbook; a second opens it read-only (D1, 2026-11-25):

```python
from lss_core import readerlock
lock = readerlock.ReaderLock('20260923_reader.xlsx')
wb = Workbook('20260923_reader.xlsx', read_only=not lock.acquire())   # save() raises WorkbookReadOnly when read-only
lock.describe()        # 'this reader writes the workbook', or who has it open
lock.refresh()         # every 30 s while open; False if another reader took it meanwhile
lock.release()         # on close, or the one click that gives up the write access (owner, Q5)
lock.request_release(note='')   # a read-only reader asks the holder (writes <workbook>.lock.request)
lock.release_requested()        # the holder: the pending request (who, when, note) or None
lock.decline_request()          # the holder keeps it; the next acquire() clears any request left
```

Reading the frames (2026-12-03, #398): `reflectivity`, `cut`, `gid_frames` and `mean_frame` take
`workers=None` and read the frames they are about to use concurrently into the memory cache first
(`lss_core.images.prefetch`; `images.read_many` returns frames read that way), so on a network drive the
round trips overlap. `None` is `lss_core.progress.workers()` (`LSS_READER_WORKERS`, else the CPUs, at most 8);
`1` reads one at a time. The values never depend on it. On a local disk (a first read faster than
`images.FAST_READ_S`) nothing is prefetched: threads do not speed up decoding.

Not yet available from scripts: background images for cuts and reflectivity, single-scan export.
(GISAXS is available since #399 part 5: section "GISAXS maps and cuts" below. GID, with background frames since #469, cuts, peak fits and burn tests followed: sections below.)

## Qc and Qoff of R/R_F (2026-11-24, F79)

```python
from lss_core import fresnel
fresnel.subphase('NaCl 6 % (1.07 M)').qc          # 0.0221: Qc from the subphase's electron density
fresnel.qc_from_density(0.3333)                   # 0.02173 (water at 25 °C)
ref = exp.reflectivity([6, 7, 8, 9]).ref           # Qz, R, σ
p = fresnel.propose_qoff(ref[:, 0], ref[:, 1], ref[:, 2], qc=0.0217)
p.qoff, p.sigma, p.note                           # NX school: -0.00029 Å⁻¹ (the window's preset is 0)
exp.reflectivity([6, 7, 8, 9], qoff=p.qoff)        # R/R_F with it
```

`propose_qoff` proposes; nothing applies it. `method='edge'` (default) fits
the plateau and the drop at the edge, ln R = ln A + ln R_F(Qz + Qoff) +
a smooth factor, by robust least squares; `method='smooth'` minimises the
roughness of ln R/R_F near the edge (the owner's by-eye criterion), robust
to one or two outliers away from the edge. `fit_qc=True` (edge only) fits
Qc too and reports their correlation: near +1, because Qc and Qoff move
the edge together, so Qc is better taken from the subphase
(`fresnel.SUBPHASES`, each density with its source; or a typed density).
σ comes from a bootstrap over the counting errors and does not include the
biases the study found (`docs/studies/qoff/summary.md`): the Qz resolution
reads as a negative Qoff, and a wrong Qc moves Qoff one for one.

**Qoff and the Qz resolution together** (2026-11-27, hand-off 09, issue #154):

```python
d = exp.reflectivity([6], errors='budget').per_scan[6]          # one scan through the edge: Qz, R, σ
beta = fresnel.subphase_beta(fresnel.subphase('water'), 10.0)   # 5.24e-9: β = μλ/4π (xraylib's μ/ρ table)
f = fresnel.fit_edge_resolution(d[:, 0], d[:, 1], d[:, 2], qc=0.0217, beta=beta, energy_kev=10.0)
f.qoff, f.qoff_err, f.sigma_q, f.sigma_q_err, f.corr, f.chi2_dof, f.flags
f.fwhm, f.sigma_alpha_urad, f.qoff_deg, f.note                   # the resolution as FWHM and as an angle
```

It fits R = N · [R_F(Qz + Qoff; Qc, β) ⊗ Gauss(σ_Q)] · (1 + a u + b u²) over 0.6 Qc to 0.030 Å⁻¹ by a
soft-L1 loss. Qc and β stay fixed at the subphase's. The errors are a bootstrap scaled by √(χ²/dof) when
that is above 1. `roughness=3.0` puts a fixed Névot–Croce roughness in R_F (default 0). The flags are
'sigma_q at its bound', 'few points below the edge', 'few points above the edge', 'ill-conditioned' and
'bootstrap failures'. Nothing applies the value. The study is `docs/studies/qoff_resolution/summary.md`.
`fresnel_absorbing` and `fresnel_smeared` are its R_F, sharp and smeared.

## A point's error, split into its contributions (2026-11-28, #213)

```python
from lss_core import error_budget as eb
b = eb.reflectivity(exp.reflectivity([6, 7, 8, 9]))
b.qz, b.r, b.sigma_meas, b.sigma_total, b.sigma_file   # per output point (sigma_file: the _ref.txt column)
b.parts['counting_signal'], b.parts['counting_background'], b.parts['excess'], b.parts['monitor'], b.parts['patch'],
b.parts['between_scans']
b.relative('patch'), b.shares('excess'), b.table()     # a part / R; a part's share of the total variance
```

The first four parts are the point's measurement error, split by their shares at the frame(s) behind it
(`ReflectivityResult.frame_parts`, kept by `Experiment.reflectivity`). They add in quadrature to `sigma_meas`
exactly. The patch part is y·√(W Σ Wᵀ)ᵢᵢ from the scale factors' covariance (`result.covariance`): correlated
from point to point, and zero on the reference scan. With `exp.reflectivity(..., between_scans=True)` (#218)
`b.parts['between_scans']` is the joins' step errors, split off the patch part exactly (Σ = Σ_fit + Σ_step,
2026-11-29); zero when the option is off, the default. All six add to `sigma_total` = √(diag C). Not in any
error bar: misses between scans (DATA_NEEDS 17b/17c) unless `between_scans` is on, the Qz offset and the Qz
resolution.

A pinhole GID map's error split (2026-11-29, #245; for the error-contributions window's GID tab):

```python
b = eb.gid(exp.gid([11, 12]))            # axes='Angles' (exact) or 'Q'
b.parts['counting'], b.parts['level_joins'], b.parts['scan_joins'], b.shares('level_joins')   # per bin: in quadrature to b.err
b.h['counting'], b.h['level_joins'], b.h['scan_joins'], b.h['joins'], b.h['level_joins_quadrature'], b.h['total']   # over beta (h), also b.v
m = exp.gid([11, 12]); m.info['join']['level_cov'], m.info['join']['unit_cov']   # the factors' covariances (log units)
```

The factors' part (level and scan joins) is common to many cells, so an integral adds it linearly: `joins` per
bin is √(level² + scan²), and `total` = √(counting² + (Σ joins)²). Since 2026-11-29 (#245 items 2, 3) the scan
joins are in σ, and each (level, scan) unit's scale carries the chain of joins it hangs on
(`docs/notes/2026-11-29-gid-factor-errors.md`). `level_joins_quadrature` is what the integral's σ held before
2026-11-29. `eb.GID_NOT_IN_SIGMA` lists what σ does not hold.

## Checking the joins (2026-11-28, DATA_NEEDS 17c)

```python
for c in exp.join_checks([6, 7, 8, 9]):        # reports only; no number of the curve changes
    print(c.summary())                         # factor, step against the truth where known, and the flags
run, checks = exp.p29_check()                  # every reflectivity series of the file
print(run.verdict)                             # did Monc follow the slit changes in this run (P29)?
```

Each `joinchecks.JoinCheck` has:
- the join's scans, its overlap and the fitted factor (ln) with its error;
- **the truth where it is known:** the calibrated foils' step, or 1 when both scans have the same absorber.
  With it come the step error `step` = ln(fitted) − ln(truth) and its pull `z`;
- the slit blades that moved (`slits`), Monc/Monp across the join (`mon_ratio`), and the minutes between the
  overlap points;
- **`slope`**, a slope change across the join (`joinchecks.slope_change`): both scans' overlap fitted together,
  with a shared curvature and a slope change for the later scan. It is flagged at |z| ≥ 3: the sample, the beam
  on it or the background changed between the scans, which no factor can absorb;
- **`p29`:** True where a slit moved and the step is about −ln(Monc/Monp), so Monc missed part of the added
  beam (PHYSICS_ISSUES P29).

`p29_check` flags the run when at least 3 slit-change joins with a known truth have a median d / ln(ratio)
between −1.5 and −0.5 and a median |d| of 10 % or more. A free join absorbs that step, so a stitched curve is
right. The flag says not to compare across slit settings without a join, and not to use a foil prior there.

## Qz shifts from where the reflection lands (2026-11-27, F42)

```python
from lss_core import detector_qoff as dq
ref = dq.sh_reference(exp, 5)                     # the reflection's row on sh scan 5's plateau: 53.010 ± 0.024 on NX
s = dq.relative_shifts(exp, [6, 7, 8, 9], 5)      # per frame: scan, point, qz, row, row_error, dbeta_rad, dqz, dqz_error
s.summary()                                       # NX: median −4e-05, range −2.3e-04 to +1.4e-04 Å⁻¹ over 96 frames
dq.relative_shifts(exp, [6], 5, reading='incident')   # δα = Δβ instead of Δβ/2
```

The detector arm follows the reflection, so at the set angle the reflection lands on one row. Each frame's row
(a Gaussian plus a constant fitted to the row profile, to about 0.02 px) is compared with the plateau row of a
sample-height scan. Δβ = Δrow × 0.172 mm / S2D_Dist, and δQz = (4π/λ) cos α · δα, with δα = Δβ/2 for a surface
tilt (the default; the owner: "usually surface tilt or curvature") or Δβ for an error in the incident angle.
Qz + δQz is where the point was measured.

The reference is taken at the alignment angle, so an offset already there is invisible to this route (the
absolute route, the direct beam against the reflection, waits on what forms the spot: issue #174). The direction
(a larger row is a larger exit angle) comes from the sh scan's direct beam when it shows. Nothing is applied.

## Fluorescence (XFNTR)

```python
exp = Experiment('sample_data/bu/2026sep/20260902')
flu = exp.fluorescence([74, 75, 76, 77, 78, 79], window=(1, 1000))
flu.save('zinc', x='qz')               # zinc_flu.txt, as "Export" in the MCA tab
```

`window` is the "Sum" range (energy with the file's calibration);
`monitor` is `'Monc'` (default), `'Monb'`, `'Mond'` or `None`;
`calibration=(c0, c1, c2)` overrides the file's; `absfac` (default
1.4247, 50 µm Al at 10 keV, `lss_core.absorbers`; at another energy use
`absorbers.factor_at(E_keV)[0]`, which the window writes in when "from E" sets
the field) is the transmission factor per absorber unit: normalised spectra
are multiplied by absfac**n, n the scan's absorber setting, which for
`getandsave_mca` scans is the last `#A` above them in the SPEC file
(`exp.scans[n].parameters['AbsorberFrom']` names that scan; no `#A` above:
no factor).
The normalised value is N · (t_real/t_live) · absfac**n / M per channel:
proportional to fluorescence per photon on the sample while the monitor
gain, energy and geometry stay the same (`physics_notes.md`, 2026-11-17;
`monitor_gain=True` (the default since 2026-12-01, as in the window: the owner, #333; give `monitor_gain=False` for the old arithmetic) also divides by the
`Monc` gain, i.e. by M·S/(5 µA/V), S from `#M Monc Gain` (the last one
above an MCA scan); scans whose gain is unknown get no factor and are
listed in `flu.unknown_gain`. `per_photon=True` divides by the incident
photons instead, N = (M − 50 Hz·t)·q(E)·S/(500 nA/V) (`lss_core.flux`,
xray_fluxor route D; includes the gain; bounds ±3.6 % below 13 keV, a
common scale not in the errors); scans where it is not known are listed
the same way). `flu.checks` is '' or what the spectra's `#@CHANN` headers say against the channels they hold
(`lss_core.fitcore.mca_checks.chann_series`, #408; as the window's Fit lines reports it), then what the
channel-width test says of the raw counts' sum when it finds a period or refuses (`lss_core.experiment.width_check`,
#458); `flu.width` is that test's whole result (None when not made). `flu.spectra` holds the
normalised spectra, `flu.rows` the [frame, Qz, energy, intensity, error]
rows. Checked byte for byte against the window's `_flu.txt` on synthetic
and real data.

## Error model

Every reduction takes `errors=`. **With none given, the default since 2026-11-28 is budget errors with
the counting part × 1.12** (`lss_core.errors.DEFAULT`; the owner, after the real split tests of
DATA_NEEDS 17a, #204). `'legacy'` gives the legacy numbers byte for byte (the legacy export files), and
`'budget'` is budget with the counting part unscaled. A dict sets the monitor model:

```python
ref = exp.reflectivity([6, 7, 8, 9], errors='budget')    # monitor: Gaussian, 0.04 %
ref = exp.reflectivity([6, 7, 8, 9],
                       errors={'mode': 'budget', 'kind': 'student_t',
                               'sigma_scan': 0.00039, 'width': 0.94, 'nu': 4.0})
ref = exp.reflectivity([6, 7, 8, 9],
                       errors={'mode': 'budget', 'kind': 'counting', 'f': 0.0, 'sigma_dark': 0.0, 'g': 10.0})
ref = exp.reflectivity([6, 7, 8, 9], errors={'mode': 'budget', 'counting_scale': 1.12})
#   the counting part of each point's error x 1.12 (C63's within-scan scale; C64; 17a): the default with no errors=
ref = exp.reflectivity([6, 7, 8, 9], between_scans=True)
#   and the step error between scans (DATA_NEEDS 17c): ref.settings['step_terms'] holds each join's X,
#   ref.settings['join_minutes'] the minutes between its overlap points, ['join_moved'] whether the sample
#   moved (#375: the step applies where it moved); an option, off by default
```

Budget applies the monitor's relative uncertainty once to each whole sum
of a frame (`lss_core/errors.py`, `docs/reports/error_propagation.md`).
The default, a Gaussian of 0.04 % at every count, and the Student t
(scale width × σ_scan, ν = 4) describe the present `Monc` electronics
(SR570 + V2F). The window's
Errors pane sets the same model (Budget, counting scale 1.12, by default), and the Script pane always writes
the matching `errors=`. A saved recipe without `errors=` was written before 2026-11-28 and remakes with
legacy errors (`lss_core.live.remake`). The Experiment layout's GID map, cut and rod recipes name it at the
default model too since 2027-01-01 (#961); before, a default-model GID recipe without it remade under legacy, with
the same numbers, since the pinhole patch reads no frame errors.

## The Script pane

The window has a "Script" pane (bottom, next to Messages). Opening a
SPEC file, exporting a patched reflectivity and exporting fluorescence
intensities add the equivalent Python
there, with every setting, merge and drop the user made; running it writes
the same files. It is also written to the log.

## One normalisation for every reduction: `pre=` (2026-12-31, #933)

Every reduction takes its whole normalisation as one object, `pre=`
(`lss_core.prereduce.PreReduction`), the one the Experiment layout builds from its norm badge, its
absorbers badge and the Pilatus and SDD/Vortex tabs of "Monitors and detectors". The old keywords keep working and mean what they always did; give one or the other,
not both (a ValueError says which clash).

```python
from lss_core.prereduce import PreReduction
pre = PreReduction(by='Monp', absorbers=False)       # by: 'Monc', 'photons', 'Monp', 'time' or 'none'
cut = exp.cut([6], 'Pix V', (90, 100), summed=True, pre=pre)
ref = exp.reflectivity([6, 7, 8, 9], pre=pre)          # the patch takes the gain and per photon out itself
flu = exp.fluorescence([3, 4], window=(9.3, 9.9), pre=PreReduction(by='time'))
gid = exp.gid([11, 12], params=dict(response='beam'), pre=pre)   # sets params' normalise, gain and absfac
```

Its fields, one section per kind of data: `by`, `gain` (Monc's), `gain_monp`; `absorbers` (every
detector's data over 1/T(n)), `absfac` (a factor per unit or `Foils`; None: each scan's own at its
energy), `calibrated_foils`; for Pilatus frames `flat_field` ('exact' or 'stored'; None follows
`images.FLAT_FIELD_EXACT`, which the old GUI sets) and the bad-pixel pass (`bad_pixel_iterations`,
`bad_pixel_factor`, offered now by GIXOS, GISAXS and the GID view image too); for Vortex spectra
`dead_time` ('real/live'), `slow_points_out` (the points of a Monc below 2000 counts/s left out and said) and
`empty_window_one_count` (an empty window's error one count's); and with the divisor `photons_dark`
(per photon, Monc's dark rate subtracted). The last three are EXAFS's treatment, on by default for every
Vortex reduction (#936); turn one off to get a path's old behaviour back. `pre.frame_kw()`, `reflectivity_kw()`, `curve_kw()` and `gid_params()` give
each reduction family's old keywords. A recipe made with `pre=` names the old keywords where they say
all of it, and `pre=PreReduction(...)` where they cannot (a flat field, a bad-pixel pass, the
calibrated foils off).

## What a result was made with: `result.provenance` (2026-12-31, #938)

Every reduction sets its result's `provenance` (`lss_core.prereduce.Provenance`; the owner: "Every
result records the settings and the factors it was made with (per frame, spectrum or point)"): the
`PreReduction` it was made with (the one given, or the one the old keywords make), the kind of data
(`'pilatus'`, `'vortex'` or `'columns'`), and one row per frame, spectrum or point with the factors as
the reduction applied them, worked out by the same functions it uses. The results that carry one:
`reflectivity`, `cut`, `gioxs` and `gioxs_frame`, `gisaxs_frame` and `gisaxs`, `gid`, `curve`,
`fluorescence`, `exafs` (merged too), `burn`, `burn_fluorescence` and `dynamics`; since 2027-01-01 (#961 row 8)
`diffuse_track` (its cut's: the frames it cut, with the background's part) and `gisaxs_track` (each frame as its
map took it, with the background's part, each background frame once). A `gisaxs_cut`'s is its map's
(`cut.map.provenance`).

```python
cut = exp.cut([6, 7], 'Pix H', (40, 60))
p = cut.provenance
p.describe()            # 'Experiment.cut: 46 Pilatus frames of scans 6–7; divided by Monc, with its gain ...'
p.pre                   # PreReduction(): the settings
r = p.rows[0]           # Factors(scan=6, point=0, divisor=223874.0, gain=1.0, photons=None, absorber=41,
                        #         absorber_factor=6319149.4, real_live=None)
r.n                     # divisor / (gain x photons x absorber_factor x real_live): the counts per unit
counts = cut.cuts[0][:, 1] * r.n        # the frame's cut in counts again
p.to_dict()             # for JSON (NaN as null); p.save('run') writes run.provenance.json
```

A row holds: `scan`, `point` (numbered from 0, as a frame's `index`); `divisor`, what it was divided by
(its Monc, Monp, counting time or 1; None where nothing was, raw counts); `gain`, that divisor's S_ref/S;
`photons`, per incident photon Monc's counts per incident photon M/N (it takes Monc's gain in, so `gain`
is 1 there; None otherwise); `absorber`, the setting n, and `absorber_factor`, A(n) = 1/T(n) as applied
(1 with the absorbers kept in); `real_live`, a Vortex spectrum's real over live time. A value times its
row's `n` gives back the counts the reduction summed (invariant I59): frames summed (Sum All) are
Σ N / Σ n, so their sum times the rows' Σ n. Fluorescence's rows follow the spectra it keeps
(`FluorescenceResult.select`); EXAFS's follow its cut (`recut`), and a merged result keeps every point
that went into it. A Reflectivity's rows have a gain of 1 and `gain_applied` False: its patch takes each
scan's level out. A GID map's settings are those of its `params` (a script's default map is per monitor
as collected, the absorbers in). A Dynamics run holds two `parts`, its GID frames' and its MCA spectra's;
`Provenance.combined([...])` joins records (one kind: their rows in turn).

A background subtracted is a part of its own (2027-01-01, #961 row 4): `cut`, `gioxs`, `gisaxs_frame` and
`gisaxs`, and `gid` called with `background=` give a record of two parts, the frames' own (as without a
background) and the background's, `reduction == 'background'`, a row per background frame with the factors the
background image applied (the first background scan's absorber factor for every frame, as
`Experiment._background_image` takes it) and `background_factor`, the factor it was taken off at (1 for `gioxs`):

```python
p = exp.gioxs([6], background=[7]).provenance
own, bg = p.parts                   # own: the record without the background; bg: scan 7's 27 frames
bg.background_factor                # 1.0
B = exp._background_image(exp.every_frame([7]), None, PreReduction())[0]   # the mean of their counts over bg.rows' n
```

`prereduce.frame_provenance(..., background=frames, background_factor=1.0)` makes one (the background's Frames
as `Experiment._background_frames` lists them); `prereduce.background_part(exp, frames, pre, factor, errors)` and
`prereduce.with_background(record, part)` are its pieces. `Provenance.combined` keeps a background part apart,
one per factor, with each of its frames once.

The Dynamics pages' runs are written by File › Export… with their provenance (#961 row 8), by these calls:

```python
from lss_core import gioxs
track = exp.diffuse_track([6], background=[7])
paths = gioxs.save_track(track, 'run', '20260923')      # run_track.txt (t, I, dI, dI_frame), run_track_trends.txt
track.provenance.save('run', files=paths)               # run.provenance.json
exp.burn(14).save('burn', '20260923')                   # burn_burn.txt and burn_burn_trends.txt, as the old GUI's
                                                        # burn test Export writes them
```

`lss_core.gisaxs.save_track` writes a GISAXS track the same way, with the position and its error. The third argument
names the SPEC file in the first line. `lss_core.trends.save_pair` writes each pair, and `trends.trend_rows` gives
the trend models' rows (`BurnResult.table()`'s).

The Experiment layout's File › Export… writes `<stem>.provenance.json` beside each run it writes (the
settings, every row, the reader's version and the files it goes with); a result's own `save` writes no
such file, so no file format changes. A recipe carries the settings (`pre=PreReduction(...)` where its
keywords cannot say them); its remake works the factors out again.

Since version 3 (2027-01-01, #961 row 2) the sidecar also says how the run was made, each a dict (null where not
recorded; a script's own `Provenance` has none of them):

- `recipe`: `text`, the recipe of the run as made, as the Script pane shows it (runnable in the SPEC file's folder),
  and `calls`, each reduction's call as `lss_core.live.parse` reads it (`method`, `args`, `kwargs`; null for one it
  cannot read);
- `error_model`: `name` ('budget' or 'legacy'), `terms` (every term, as `lss_core.errors.as_model` reads back:
  `ErrorModel.terms()`) and `describe`; `{'name': 'none', 'why': ...}` where the reductions take none;
- `monitor_rule`: `taken` (False with `why` where the reduction does not take the rule); `applied`, `settings` (the
  whole rule as the reduction took it), `left_out` (each point's `scan`, `point` and the test, `why`; null where the
  result does not say point by point, as EXAFS) and `notes`.

`prereduce.error_record(errors)` gives the error model's record. `Provenance.from_dict(d)` reads back what
`to_dict()` gives or `save` wrote (the settings from their script, read as a recipe's, never executed).

Since version 4 (2027-01-01, #969 item 24) the record's `results` (`p.results`, the sidecar's `results`) keeps what
the reduction found and then used: a pinhole GID map's S4–detector distance, `distance_mm`, `distance_error_mm` (null
unless calibrated) and `distance_source` ('calibrated'; 'set', typed or the worksheet's Fit; 'header', the value where
every frame's header agrees). It is the map's `info['join']['distance']` (`lss_core.gid.distance_results`), and the
derivation's Pinhole map writes it. Every other record has `{}`, as has a record of version 3 read back.

`p.left_out` (#961 row 9; the sidecar's `left_out`, each `scan`, `point`, `why`) names the rows read that the result
does not use, with why. Reflectivity's rows are every frame read; its `left_out` holds those masked (`'masked'`),
excluded for full counters (`'saturated'`), left out by the monitor rule (`'monitor rule (spike)'`, the test) or
dropped at a join (`'dropped at join 2'`, numbered from 1), so `len(p.rows) - len(p.left_out)` frames make the curve;
`describe()` says "96 Pilatus frames of scans 6–9 (94 used; 2 masked)". Its `errors` names its model, and its notes
are the result's (`'join 1 (S# 6 → S# 7): ...'`) and where each scan's join factor and the normalisation are: the
`_ref.cov.json`'s `terms[stitch].provenance.fac` and `normalisation.norm`.

## How a result was made: `result.provenance.derivation()` (2027-01-01, #960)

A result's derivation is the mathematical operations performed on its data, in order, built from its provenance (the
settings as resolved, a `Factors` row per frame, spectrum or point) and the chains (`lss_core.chains`):

    d = exp.cut([6], 'Pix V', (90, 100)).provenance.derivation()
    print(d.text())                                  # each step, its equation, the values used
    open('cut.tex', 'w').write(d.to_latex(standalone=True))   # a LaTeX document (amsmath)
    open('cut.mmd', 'w').write(d.mermaid())          # a flow chart; d.dot() for Graphviz
    d.to_dict()                                      # JSON; Derivation.from_dict reads it back

- Each `Operation` has its chain step, the function that does it, its `Math`: the value's equation, σ's
  propagation, the symbols, whether it applied (and why not), and who did it (camserver upstream, or the reader).
  It also has the settings that chose it and the values it used (the divisors, gains, A(n), n of the rows).
- A step that did not apply (the absorbers kept in, no bad-pixel pass, the counting time's gain) is listed with why.
  It is dashed in the flow charts.
- An experiment's own steps after its chain get their formulas one experiment at a time (#960 item 5;
  `lss_core.derivation.DONE` lists those written: Line cuts, GIXOS and the diffuse track, GISAXS, Reflectivity, GID,
  EXAFS (its `exafs.fitted` results too), Fluorescence (XFNTR), whose Fit lines and merges the recipe's
  `flu.fit_lines(...)` and `flu.merge(...)` record, Alignment, whose curves' recipe is one `exp.curve(...)` a
  scan, and Dynamics and burns, whose steps apply by the record: a burn (`exp.burn(...)`), a fluorescence burn
  (`exp.burn_fluorescence(...)`) or a run (`exp.dynamics(...)`); `derivation.PARTLY` holds an experiment being
  written, with its steps written so far). The others say
  "formula to come". A GID map's steps read its recipe's `params` (a GIDParams' text, read with
  `lss_core.live.value`, never executed), and its Cuts and rods every cut the recipe records
  (`derivation.calls_of(prov)`: the map's call, then its cut's and its rod's, each with its `gid_cut`); its Pinhole
  map writes the distance the record's `results` keep. A step reads the recipe's call where the record keeps one (`Provenance.recipe`, which File › Export… and the saves record; a
  script's own `result.provenance` has none, so its formulas stay general and say so), the factor of the
  record's background part and, for a Monitor rule step, the rule as the reduction took it (`Provenance.monitor_rule`,
  File › Export…'s record): `derivation.own_context(prov)` gives what the steps read. To see a recipe's effect from a
  script, give the record one: `dataclasses.replace(prov, recipe=expgui.madewith.recipe_record([text], spec))`.
- A record of parts (a result with its background) has the experiment's steps once, after the parts' chains;
  `derive(prov, own=False)` leaves them out. A step whose formula is a textbook's names it in `Math.refs`.
- The provenance records what the derivation needs: `flat_field_reading` ('exact' or 'stored', as a flat field of
  None resolved when the result was made) and `errors` ('budget' or 'legacy'). `Provenance.save` writes the
  derivation into the `.provenance.json` sidecar (version 2; 3 since #961 row 2; 4 since #969 item 24, above).
- `python -m lss_core.derivation NAME.provenance.json --latex OUT.tex --mermaid OUT.mmd --dot OUT.dot` renders a
  sidecar's derivation; with no option it prints the text.

## Lower-level pieces

| Module | What |
|---|---|
| `lss_core.experiment` | `Experiment`: scans, frames, reflectivity; `exp.refreshed()`: a new Experiment brought up to date with a file still being written, by reading only what it gained (the same scans as `Experiment(file)`; #414) |
| `lss_core.reflectivity` | per-frame signal, scan ordering, merging repeats, drops, patching, normalisation, saving |
| `lss_core.fitcore.fluorescence` | spectrum normalisation, window sum, Fit lines, `_flu.txt` |
| `lss_core.fitcore` | **the fit code, vendored from xrf-fitbench** (#447): `peaks`, `fluorescence`, `xrf_conditions`, `xrf_lines`, `mca_checks`, `xrf_pymca`, `confidence`. The old names (`from lss_core import peaks`) still work and are the same modules, so older scripts and saved recipes run unchanged |
| `lss_core.normalise` | monitor and absorber normalisation of a frame |
| `lss_core.prereduce` | `PreReduction`, every reduction's normalisation in one object (`pre=`; #933); `Provenance`, what a result was made with (`result.provenance`; #938) |
| `lss_core.stitching` | joining two curves (`join`), Fresnel reflectivity |
| `lss_core.images` | `read_pilatus`: fast, cached, bit-identical image reading; `prefetch` / `read_many`: many frames read ahead on threads (#398) |
| `lss_core.progress` | progress, Cancel and threads without Qt: `Progress`, `parallel_map`, `BackgroundTask`, `workers` (#398; next section) |
| `lss_core.cache` | the memory cache (budget from `LSS_READER_RAM_CACHE_MB`) |
| `lss_core.numbers` | number parsing for SPEC/MCA text, without `eval` |
| `spec_routines.specread` | the SPEC reader (no Qt needed) |

## Progress, Cancel and threads (2026-12-03, #398)

**How many threads:** a call's `workers=` where it takes one, else `LSS_READER_WORKERS`, else the CPUs (at most 8).
`1` runs everything on the calling thread. Results never depend on it (invariant I47): each item is computed alone
by the same code, and the results are put back in item order. Threads pay where the time is a wait: frames on a
network drive, the GID patch's large arrays. They do not speed up many small fits, because Python runs one thread
at a time (`docs/notes/2026-12-03-speed-progress-threads.md` has the measurements).

**Two kinds of `progress=`:**
- **An `lss_core.progress.Progress`**, thread-safe, taken by `fit_lines`, `fluorescence.fit_line_series`,
  `fit_line_series_recommended`, `peaks.fit_series`, `images.prefetch`, `progress.parallel_map` and
  `exp.gid(..., progress=)` (#399 part 3: checked before the patch, as each Qz level of a pinhole map is mapped, and
  after the patch; the legacy patch only before and after) and `exp.qres_run(..., progress=)` (#864: one step per
  edge of the run fitted, Cancel between edges; the edges fitted are kept for the next call).
  `p.snapshot()` (label, fraction, text, elapsed, remaining), `p.fraction` (None while the total is unknown) and
  `p.text` can be read from any thread. `p.cancel()` makes the work raise `progress.Cancelled` at its next step.
- **A callback**, the older kind: `exp.burn(..., progress=f)` is called as `f(stage, *args)` (#302, the live
  drawing), and `gid.pinhole_patch(..., progress=f)` as `f('level', k, n)`, then `f('joined', n, n)` (#303).

A long call on a thread, watched and cancellable, as the window runs Fit lines:

```python
from lss_core import progress as pg
flu = exp.fluorescence(scans, window=(8.2, 9.1))
task = pg.BackgroundTask(lambda p: flu.fit_lines(options, progress=p), label='Fit lines')
while not task.wait(1.0):                     # task.cancel() stops it between two spectra
    s = task.progress.snapshot()
    print(s.label, '…' if s.fraction is None else '%.0f %%' % (100 * s.fraction), s.text)
fits = task.get()                             # the result, or the error raised in the thread (pg.Cancelled)
```

`pg.parallel_map(fn, items, workers=None, progress=None)` is `[fn(x) for x in items]` on threads: results in item
order, and the first error by item order is raised. `pg.ensure(p)` returns `p`, or a silent `Progress` when `p` is
None, so library code never tests for None. No Qt object may be touched inside the work. The window polls the
`Progress` from its own thread (`statusprogress.py`), and every `BackgroundTask` shows in its status bar.

## Absorbers and the known ratio (2026-11-18)

- `absorbers.calibrated(E_keV)`: the calibrated foils (every Al energy, ≤ 15 keV),
  or None. Pass it as `absfac=` wherever a number was accepted
  (`exp.fluorescence(..., absfac=absorbers.calibrated(10.0))`); the
  factor at setting n is then `foils.factor(n)`.
- `foils.step(n_a, n_b)`: (ratio, relative error) between two settings.
- `absorbers.transmission(E_keV, n)` (2026-12-11): what SPEC's `abs n` lets through, as a dict: `foils` (the
  foils in, by weight: 52 = 4 + 16 + 32), `thickness_um`, `transmission`, `rel_error` (1 sigma), `factor` = 1/T,
  `nominal_transmission` (50 µm Al per unit), `aluminium_assumed` and `note`. Always a number from 2 to 100 keV;
  above 15 keV it is marked `aluminium_assumed`, since the foils there are not known (copper at 30 keV). From
  the command line (Tools > Reflectivity patching > "Absorber transmission" is the same):

      python -m lss_core.absorbers 10 abs 52 abs 2       # one line per setting, then a note
      python -m lss_core.absorbers 1.23984 --angstrom 3  # the energy from SPEC's #W wavelength
      python -m lss_core.absorbers 7.5                   # every setting, 0-63
      python -m lss_core.absorbers 10 52 --json          # one JSON object per setting, for other programs
- `exp.reflectivity(..., factors={join: (factor, error)})`: use these
  instead of the fitted patch factor at those joins (join 0 is the first
  pair). The window writes this when it used the known ratio.

## Workbook (2026-11-21)

    from lss_core import workbook
    wb = workbook.Workbook(workbook.path_for(spec, out_dir))      # <SPEC file>_reader.xlsx
    rid = wb.add_result('line cut', [11], cut.cuts[0], ['Qxy', 'I', 'dI'], label='S# 11 F# 20',
                        note='first look', fits=[('S# 11 F# 20', fits[0])])
    wb.save()
    wb.results(kind='line cut'), wb.data(rid), wb.fits(scan=11), wb.settings('peak_fit')

The window's Save buttons do the same (and every finished reduction is
saved automatically); the sheets are described in `lss_core/workbook.py`.

Series, stale results and remakes (2026-11-22):

    from lss_core import series, live
    info = series.scan_info(spec.Data, spec.Par)           # spec: a spec_routines.specread
    found = series.all_series(info)                        # lined and guessed series
    s = workbook.series_for([6, 7, 8, 9], found)           # the dict add_result(series=...) stores
    stale = wb.mark_stale(found, points={6: 21, 7: 21})    # {result id: why it is out of date}
    call, res, used, pts = live.remake(row['recipe'], scans, exp, then, now)   # parsed, not executed
    kind, items = live.item_for(call, res, used)
    X, Y, V, E = wb.map(rid)                               # a saved GID map, as a grid

## Exporting a saved result (2026-12-01, #286)

The window's Export writes from a saved result too, so a script, "Export all..." and the window give the same
files from the same workbook row (`lss_core.export`):

    from lss_core import export, workbook
    wb = workbook.Workbook(workbook.path_for(spec, out_dir))
    for row in export.exportable(wb):                      # the latest version of each result, newest first
        print(row['id'], row['kind'], row['scans'], row['label'], export.formats_for(row['kind']))
    done = export.export_result(wb, 'R0003', 'extracted_data/20260923_S6-9', ('ref', 'rrf', 'ort'),
                                options={'owner_name': 'A. Name'}, spec_file=spec)
    done.files, done.replaced, done.missing                # what was written, what it replaced, what it could not
    export.exports_of(wb, 'R0003')                         # the export records of R0003 (Saved rows of kind 'export')

- **Formats:**
  - a reflectivity has `ref` (`_ref.txt`), `rrf` (`_rrf.txt`, made from R with the Qc and Qoff it was saved
    with), `ort` and `cov`. The `cov` sidecars are made again from the recipe, so they need `spec_file`; they
    are written only when the patch made again is the saved one. The `.ort` needs the header saved with the
    result (`settings['orso']`): the old window's saves keep it since 2026-12-01, the Experiment layout's since
    2027-01-01 (#961 row 7, the corrections in the layout's words, `expgui.refl.corrections`); a result saved
    without one has `('ort', '<id> was saved without the ORSO header (...): reduce it again and Save, in either
    window')` in `done.missing`.
  - Every other kind has `txt`: the saved columns, under a line of their names.
- **The record:** `export_result` records the export in the workbook and saves it. Pass `record=False` to
  leave the workbook alone, or use `export.export(export.Record.from_workbook(wb, rid), base, formats)`.
- **Several at once** (File > Export all..., #287): `export.export_all(wb, ['R0003', 'R0007'], ('ref', 'rrf',
  'txt'), spec_file=spec)` writes into the `extracted_data` folder beside the SPEC file (made when missing; pass
  `folder=` for another). Names follow F105 (`export.base_for`), and each export is recorded. It returns
  `(folder, made, [Exported])`.
- **Provenance** (2027-01-01, #961 row 6): a saved result keeps what it was made with.
  - `wb.add_result(..., provenance=d)` stores it, and `wb.add_provenance(rid, d)` for a result saved first. `d` is
    `result.provenance.to_dict()` with `'derivation'` its derivation's dict, as `expgui.base.provenance_dict` makes
    it; the layout's saves store one with each result that has data.
  - `wb.provenance(rid)` reads it back; None for a result saved before then.
  - `export.export_all(..., provenance=True)`, as File › Export… calls it, writes `<base>.provenance.json` beside a
    reflectivity's files. For any other kind it is named as its text file (`<base>_<kind>[_<label>].provenance.json`,
    `export.provenance_stem`), so two results of the same scans never share one. It is the file the result's export
    on show writes, but for the files it names (`export.write_provenance`).
  - A result saved without one gets none; its `missing` says so.
- **Precision:** the workbook keeps about 16 significant digits, so a value read back can differ from the
  reduction's by one unit in the last place. The `%.4e` files are the same bytes.

## Peaks (2026-11-21)

    from lss_core.fitcore import peaks
    res = peaks.fit(x, y, sigma)                          # find and fit, automatic
    res.peaks[0].centre, res.peaks[0].fwhm, res.peaks[0].area, res.chi2_dof, res.ok, res.message
    res = peaks.fit(x, y, sigma, peaks.FitOptions(shape='pseudo-voigt', background='quadratic', n_peaks=2))
    fits = cut.fit(peaks.FitOptions())                    # every cut of exp.cut(...), as "Fit peaks"
    ref, each = peaks.fit_series(energy, spectra, sigmas, peaks.FitOptions(centres=(6.93,)))   # MCA series
    line = peaks.fit_lines(energy, counts, [6.40, 7.06], sigma)
    shape = peaks.fit_scan(x, y, sigma)                   # 'peak', 'edge' or 'box' (SpecPlot); fit_edge for half-cuts

`fit_series` fits the sum of a series of spectra for the lines' positions
and widths, then each spectrum with those fixed (owner's rule for MCA
series); each spectrum by Poisson maximum likelihood (`weights='poisson'`,
the default since 2026-11-24; `weights='data'` for least squares weighted
by the σ given, as before). `peaks.find_peaks` alone gives the candidates.
"Fit peaks" in the window writes the `cut.fit(...)` call to the Script pane.

The MCA tab's "Fit lines" fits each spectrum two ways (F110, the owner's
decision of 2026-11-26, revised the same day), and so can a script:

    from lss_core.fitcore import fluorescence as fl
    both = fl.fit_line_series(flu.spectra, peaks.FitOptions(centres=(8.64,), x_range=(8.3, 8.9)))
    both['each'][k].peaks[both['j']].area / both['step']   # the reader's fit of spectrum k: the default (_flu.txt)
    both['xeray']                         # one XeRayFit per spectrum, beside it (_flu_xeray.txt)
    r = fl.xeray_fit(energy, y, sigma, x_range=(8.3, 8.9), centre=8.64)   # XeRay on one spectrum
    r.area, r.area_err, r.centre, r.fwhm, r.ok, r.message
    both['fallback']                      # '' or why the sum's line was not used (#259) and how: the fallback's numbers (#407)
    both['fallback_kind']                 # '', 'asked', 'centre' (at the sum's line) or 'scaled' (errors times sqrt(chi2/dof))
    both['refused']                       # '' or why there is no reader number (no energy or box, the line outside the box)

The reader's fit is Poisson, with the Si escapes stripped
(`strip_escapes=True`) and the line's position and width from the sum of
the series; `detector_width=True` (with `noise_kev`) fixes the width at the
detector model's instead, which needs the detector's own noise. The default, `detector_width=None`
(since 2026-12-01, the owner, #334), takes the detector's width for a single spectrum and the sum's
for a series; `False` keeps the free width for one spectrum too. When the line found in the sum cannot be the element's (width outside 0.5–2.5 × the detector model's FWHM at the
line, or the centre more than half that width from the line asked for; `fl.credible_line`, 2026-11-29, #259), the
sum's shape is not used (`credible=False` keeps the old behaviour). Then, or when the sum shows no line, every
spectrum is fitted at the detector's width with the centre fixed at the asked energy, over the box, with the
options' own `shape` (since 2026-12-22, #739: a Gaussian whatever the `shape` before; a pseudo-Voigt's
Lorentzian share is fitted once on the sum at that centre and width, `fl.FALLBACK_ETA` where that fit finds no
line) (the fallback, 2026-12-03, #407; the owner: "Refusal is not an option for fitting"): `both['each']` holds signed areas with
their errors, `both['fallback']` says why and how, `both['refused']` stays ''. The fallback's error is
conditional on the detector's width (the width's own uncertainty is not in it; with the noise not set,
`noise_set=False`, the width is an assumption and `fallback` says so). Where the fixed-shape fit does not describe
the sum (its χ²/dof above `fl.FALLBACK_MISFIT_CHI2`, 10: a strong line off the asked energy, or far wider than the
detector's), it runs at the line the sum's own fit found, if that fit does, else each spectrum's errors are times
√(its χ²/dof) where above 1 (`both['fallback_kind']`). Without a line energy or a box, with the line asked for
outside the box (by more than a detector width), or with `fallback=False`, there is no number, as before:
`both['each']` is empty and `both['refused']` says why. After `flu.fit_lines(...)` that falls back,
`flu.save(...)` writes ', fallback: <why>' in the files' header (`flu.header()`). Since
#407 the series fit also uses the whole box when `FitOptions.window` is 0 (before, about ±1.1 FWHM around the
line). Beside the fallback (or where there is no number) `both['limits']` holds, per spectrum, the line's area at
the detector's width and the asked energy with a 95 % Feldman–Cousins interval (`fl.line_limits`, 2026-12-02,
#261): `upper`, `area`, `error`, `lower`, and `limit` True where the interval reaches zero (quote the upper end
only). `strip_escapes='auto'` (an option, 2026-12-02, #261) fits the Si escape's size and offset on the series'
sum where it matters and stands apart from the line (`fl.fit_escape`; `both['escape']` says what was done and
why), else strips as `True` does; `'fit'` always fits it. On the public 6.1 keV blanks it removes Ti K's −3σ
bias (`docs/notes/2026-12-02-escape-fit-and-limits.md`). Both keep the sum's escape only if its size is never
negative and within `fl.ESCAPE_SIZE_FACTOR` (5) of the strip's, Reed's fraction times `escape_scale` (the
guard, 2026-12-20, #739); otherwise `both['escape']['guarded']` is True, the spectra are stripped at
`escape_scale`, and `both['escape_scale']` says so (it said 1 under `'fit'` before). XeRay is one
Gaussian on a straight line by unweighted least squares, with the error
√(counts in the window): too small where the background is large (the XRF
shootout's pull SD 1.92). `fl.merge_rows` merges every (I, σ) pair of a row.

An ORSO file (the format v1.2, via orsopy; 2026-11-27, F25), as Export writes it with "+ ORSO":

    from lss_core import orso
    orso.write_ort('run.ort', ref.ref, spec_path, [6, 7, 8, 9], 1.23984, owner_name='...', owner_affiliation='...',
                   sample_name='dppc', corrections=['...'], call='ref = exp.reflectivity([6, 7, 8, 9], ...)')

With `sqz='edge'` (as Export since 2026-11-29, #168) it adds sQz, the Qz resolution fitted at the curve's own
critical edge, or leaves it out where that fit is flagged, saying why in the header; `qc=` and `beta=` (default
water's) are the subphase's. `orso.edge_sqz(ref.ref, qc=0.0217, energy_kev=10.0)` gives (σ_Q, text) alone, or
(None, the reason).

    orso.write_ort('run.ort', ref.ref, spec_path, [6, 7, 8, 9], 1.23984, sqz='edge', qc=0.0217)

The absorber factor (2026-11-29): `exp.cut` and `exp.fluorescence` take each scan's from its energy, as the window's
"from E" does: the calibrated foils at every Al energy (≤ 15 keV), else 50 µm Al per unit at the energy
(`exp.absorber_model(scan)`; `absfac=` overrides it, a number per unit or `absorbers.calibrated(10.0)`). Before
2026-11-29 the default was 1.4247 per unit at any energy; a recipe without `absfac=` written then remakes that way.

A summed cut that leaves out the pixels of a frame that Poisson cannot explain from the other frames (F40,
2026-11-29; frames at the same conditions; `reject=` a false-alarm budget, True for `stack.P_FALSE` = 1e-3):

    c = exp.cut([14], 'Pix H', (40, 60), summed=True, reject=True)
    c.rejection.summary(), c.rejection.mask      # lss_core.stack.Rejection: what was left out, per frame
    # on frames of your own: stack.find(counts, monitors) and stack.masked_sum(data, errors, monitors, mask)

Pilatus 1M scans (F17, 2026-11-29): a scan whose header has `#B5 x y distance 0` takes its frames from
`pilatus1m/` beside the SPEC file and its beam pixel and distance from `#B5`; `exp.image_folder(scan)` says where.
`exp.frames`, and what is built on it, then read them as the 100K's. The beam pixel is right (#236). On the 1M the
reflection moves along columns, either way or not at all (the 1M's stage may follow it), so `exp.reflectivity` finds
the spot on each frame from the scan's frames before it (#238, `reflectivity.SpotTrack`, `frame_row(axis='columns',
track=)`), as the window's Ref Patch does; `r.spots[(scan, point)]` is (column, row, found) of each 1M frame's box.
`detector_qoff` still assumes rows (F18).

    from lss_core import reflectivity as refl
    track = refl.SpotTrack(wavelength, distance)          # one per scan, fed its frames in order
    row, info = refl.frame_row(det, image, error, monitor, beam_xy, qz, (21, 11), 0.5, 'H', distance, False,
                               axis='columns', track=track)
    info['centre'], info['expected'], info['found'], info['search']

Det_Th positions for a patched GID scan (F32, 2026-11-29): a frame of an earlier scan is the template (its slits,
distances, incidence), and each 2θ bin of the range is seen at least `looks` times (24, NX 11's):

    from lss_core import gid_design
    t = gid_design.from_experiment(exp, 11)
    d = gid_design.design(t, (15.0, 19.0), looks=24)        # ends='inside': the looks ramp up at the ends
    d.summary(), d.spec_line('5'), d.table()                # 'ascan dth start finish intervals 5'; Det_Th, 2θ and Qxy ranges

Two options of a GID map's distance calibration (#937). `GIDParams` leaves both off, so a script or a recipe that does not name them calibrates as before; the Experiment layout's GID page has both on by default (the owner, 2026-12-31: "turn on by default") and its recipes name them: `GIDParams(distance_peak_per_monitor=True)` finds the calibration's peak per monitor alone, the frames' scale (absorbers, gain, per photon) left out, and `GIDParams(distance_per_monc=True)` calibrates on each frame's Monc whatever is divided by. Each makes a change of that setting reuse the calibrated distance; a recipe names an option only when it is on.

How a GID map's frames are normalised (2026-11-29, the owner): `GIDParams(normalise=...)`:
- `'monitor'` (the default): per Monc count, with no absorber factor, as always;
- `'absorbers'`: × A(n) per frame, from each scan's energy, or `absfac=`;
- `'photons'`: photons out per photon in.

`exp.gid(...).warnings` says when a per-monitor map mixes absorber settings.

    m = exp.gid([11], params=gid.GIDParams(normalise='absorbers'))

A cut of a GID map in Q, as the window's GID cut (2026-11-27, #145):

    gid = exp.gid([11], axes='Q')
    cut = gid.cut('Q H', (0.05, 0.10))     # (N, 3): Qxy, the sum over the Qz rows in the range, its error; 'Q V' along Qz

The error of a cut or an integral of a pinhole map (2026-11-29, #245) adds the level-join part linearly over the
cells it is common to: √(Σ counting² + (Σ join)²). `gid.products('Q')['err_parts']` holds the two parts; `join`
holds the level and the scan joins' factors together (since 2026-11-29).

A peak fitted on a Q H cut of a pinhole map made at a calibrated S4-detector distance takes that distance's error
too (2026-12-07, #498): every feature moves together when the distance is off, so it is in no cell's σ. Add it to
the fit's σ in quadrature, as the window's Fit peaks does:

    from lss_core.fitcore import peaks
    fits = peaks.fit_all(cut[:, 0], cut[:, 1], cut[:, 2])
    p = fits[0].peaks[0]
    sd = gid.distance_error(p.centre, (0.05, 0.10))       # 1/Å; None for a typed or the header's distance
    total = (p.centre_err ** 2 + (sd or 0) ** 2) ** 0.5   # gid.distance_error(c, axes='Angles') for a 2θ centre

The same in two calls (2026-12-08, #503), as the window's Fit peaks on its GID cut and as a saved fitted GID cut's
recipe writes it:

    fits = gid.fit_cut('Q H', (0.05, 0.10), peaks.FitOptions())          # peaks.fit_all on gid.cut(...)
    sds = gid.cut_distance_errors('Q H', (0.05, 0.10), fits)              # per fit, per peak; None for 'Q V'

Since 2026-12-07 (#501) each cell of a pinhole map holds the intensity at its bin's centre; before, it held the
mean over the pixels in the bin, at their mean 2θ, 0.08 bin off the centre (median on NX 11 + 12; up to 0.4 bin).

One scan's column against another, as the SpecPlot saves it (2026-11-27, #145; the recipe of a saved
SpecPlot curve, remade live when the scan gains points):

    c = exp.curve(4, 'sh', 'Apex2', monitor='Monc', fit=True)   # c.x, c.y, c.err, c.columns; c.fit: the scan-shape fit

From a fluorescence result, as the window's "Fit lines" (2026-11-27, #145; Export after Fit lines writes
this line to the Script pane):

    flu = exp.fluorescence([3], window=(5.6, 7.2))
    flu.fit_lines(peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(5.6, 7.2)))   # rows: the reader's fit, then XeRay's
    flu.save('zinc', x='qz')            # zinc_flu.txt (the reader's fit) and zinc_flu_xeray.txt
    flu.fit_lines(..., strip_escapes='auto')   # the Si escape fitted where it matters (#261)
    flu.fit_lines(..., escape_scale=1.34)      # the escape stripped at 1.34 x Reed's fraction (#548)
    flu.fit_lines(..., width_law=True)         # held widths follow the count rate, as the window's default (#739)

**Width law C** (#739; its switch "Line width follows the count rate" is on by default in the window, the owner's
choice of 2026-12-21): `fit_lines` keeps `width_law=False` as its own default, so that a recipe saved before the law
is remade as it was. A script that calls `fit_lines` without it therefore gets the fit from before the law (every
held width the detector's at the noise, no rate term, and the Width 'detector' on a series the detector's, not the
series' own); pass `width_law=True` to fit as the window does. The window's recipe writes `width_law=True` wherever
its switch is on and the law can move the fit (the MCA files give per-element rates, or the Width is the
detector's); elsewhere both give the same fit, and the recipe leaves it out. So a recipe made where the law could
not act carries no `width_law`, and reused on data that has rates it fits with the law off: add `width_law=True` to
have it on.

Under a preset whose Model is 'per-element' or 'fit-lines', or whose Main result is Combined, the fit runs
through the one entry, as the windows run it (#809 item 2). The recipe then carries the preset as the call's last
keyword, and `elements=True` where the elements were fitted:

    flu = exp.fluorescence([3], window=(5.6, 7.2), elements=True)
    flu.fit_lines(peaks.FitOptions(...), poisson=True, ..., preset={'background': {...}, ..., 'fit': {'main': 'combined', 'model': 'per-element'}, ...})
    # rows: Combined (the elements' fits added) where it is the main result; flu.lines the Sum, flu.elements_fit the elements
    flu.fit_lines(..., sum_rows=True, preset={...})   # the sum's rows under Combined, as the Experiment layout writes them

Under 'two-models' with the sum's rows (every built-in) the keywords are the whole fit, and the preset stays a
`# preset:` comment before the call. The method chosen from the conditions is not remade through the one entry
(`fitlines.remake_refusal` says so).

On an energy scan across an edge of the line, the window first measures the escape's size on the points below the
edge and strips the whole scan at it (#548 part 2): `lss_core.fitlines.scan_escape(spectra, pars, options,
strip_escapes)` gives that dict (`used`, `scale`, `error`, `why`), or None where it does not apply;
`lss_core.fitcore.fluorescence.escape_scale(spectra, beams, edge_kev)` fits it directly. `escape_scale=1.0`, the
default, is Reed's fraction, as before.

Where the sum's line was not used (the fallback, or no number), `save` also writes zinc_flu_limits.txt: x, the 95 % upper end, the area, its
error, the lower end, and `limit` or `interval` (#261).

With `flu.fit_lines(..., pymca=True)` (2026-11-29, the owner's option; needs PyMca5) PyMca's area (SNIP 15) is
kept beside the reader's in `flu.pymca` (`fits`, `group`, `notes`), and `save` adds zinc_flu_pymca.txt. The element
is named from the line fitted (`pymca_group='Zn K'` names it). `pymca_mode='series'` (the default: shapes and
continuum from the series' sum, amplitudes per spectrum) or `'each'` (each spectrum alone, for series where the
line changes a lot).

`fit_lines`, `fluorescence.fit_line_series`, `fit_line_series_recommended` and `peaks.fit_series` take
`progress=` (#398): an `lss_core.progress.Progress`, stepped once per spectrum in each part of the fit (XeRay's,
the reader's, the limits; `fit_series`: the sum, then each spectrum). `progress.cancel()` from another thread makes
the next step raise `progress.Cancelled`, between two spectra. The numbers do not depend on it.

## Burn tests (2026-11-21)

```python
burn = exp.burn(15)                            # NX school: a GID burn scan
burn.rows                                      # (46, 486): the rows of the mean frame's signal (Q-BURN-6)
exp.burn(15, rows=None)                        # every detector row, as before 2026-11-24; or rows=(first, last)
print(burn.summary())                          # verdicts, best models, the 5 % time
burn.trends['centre'].table()                  # every model: chi2/dof, AICc, Δ, weight, parameters
cols, values = burn.data()                     # time and each quantity with its error
burn = exp.burn(14, estimator='moments', time='clock', threshold=0.10, qxy_range=(1.40, 1.52))
d = exp.dose(14)                               # photons each point gives the sample (lss_core.dose, F98)
d.per_point, d.cumulative(), d.total(), d.unit, d.notes, d.bounds
exp.dose(14, unit='monitor')                   # Monc counts at 5 uA/V with the absorbers taken out: M/(A g)
from lss_core import reciprocity               # beam damage or the sample by itself? (F76)
v = reciprocity.dose_or_time([reciprocity.from_result(exp.burn(n), 'centre') for n in (14, 15)])
v.verdict, v.beta, v.beta_ci, v.weight_dose    # NX: 'neither', 0.85 [0.80, 0.89], 1.00 (on counting errors alone)
reciprocity.dose_or_time(burns, strip_scatter=0.88 / 3600)   # admit the strips' own scatter (C54: 88 %/h)
reciprocity.dose_or_time(burns, strip_relative=1.13)          # as a share of each rate: C54's repeats fit this better
reciprocity.dose_or_time_rates(fluxes, rates, errors)         # from a table of drift rates (any unit, the same for all)
reciprocity.strip_scatter_fit(groups, relative=True)          # ρ (or τ) by REML from repeats: [(rate, σ), ...] per flux
exp.dose(14, beam_mm=(2.0, 0.1))               # photons/mm2 of footprint, for a beam of that width and height
exp.dose(14, shutter='open')                   # fast mode: the beam also between points (from the point times)
h = exp.beam_height(near=7)                    # the beam's height from the height scans' rising edge (#60's rule)
h.height_mm, h.source, h.note, h.refused       # 1.0645 x the median rising FWHM; or the default 0.040 mm (10 keV, S1 <= 0.04)
exp.dose(7, beam_mm=(1.0, h.height_mm))        # the peak dose per mm2 (the width typed: it is not measured)
burn = exp.burn(14, axis='dose')               # trends against the dose; the limit is a dose
r = exp.dose_summary(14, beam_mm=(1.0, h.height_mm))   # the dose as peak and average, the peak split (F109)
r.peak, r.average, r.top, r.rest, r.area_mm2, r.text() # NX 14: 1.54e12 peak, 6.0e11 over 43 mm2 (90 % of the dose)
exp.dose_summary(14, beam_mm=(1.0, 0.033), extent=0.5)  # the extents: the area that received 50 % of the dose
w = exp.beam_width()                           # sqrt(2 pi) sigma_x from S1 horizontal slit scans; else the 1 mm prefill
w.width_mm, w.fwhm_mm, w.source, w.profiles, w.refused
exp.beam_width(scans=[31, 32], counter='Pilatus', monitor=None)   # named scans; the counter as recorded
from lss_core import dose
dose.dose_map(per_point, sin_alpha, width_mm, height_mm)   # the same from any doses and incidences
burn.dose, burn.dose_unit, burn.dose_scale     # the axis: NX 14 in '1e+12 photons' (dose_scale 1e12), 28.9 at the end
```

Reflectivity geometry (Det_Th 0): the Ref Patch ROI per Monc (`slit`,
`bg_offset`, `direction`); GID: the strongest peak's integrated intensity,
position and FWHM per Monc (`estimator` **'separated' (the default since 2026-11-28, the owner)**: the stretched
reading with the broad shoulder split off and held unstretched, its amplitude free per frame (then the quantity
'shoulder' as well), falling back to 'stretched' where no shoulder is kept; 'stretched'; 'separated_held'
(the amplitude held at 1, a check); 'moments' (legacy arithmetic) or 'fit' with `fit=FitOptions(...)`. The
names 'template', 'split' and 'split_fixed' of before 2026-11-27 still work. For GID, `companion=True`
(default) measures the other of separated/stretched too: `burn.companion` {'estimator', 'values', 'trends',
'reference'}, and `burn.summary()` adds its verdicts. A saved recipe without `estimator=` remakes with
'stretched', its default then), and
`lss_core.burn.frame_model(burn.reference, burn.frame_fits[k], x)` the
curve fitted to frame k; `qxy_range` to
choose the peak; `rows` the pixel rows summed: 'mean', the default since
2026-11-24, where the mean frame's signal is; None, all; or (first, last)). Each quantity over `time`
('exposure' default, or 'clock') is compared over `models`
(`lss_core.trends.MODELS`) by AICc; `trend_errors` 'scatter' (GID default)
or 'given'. `lss_core.trends.compare(t, y, sigma)` does the comparison for
any series. **An exponential's time constant must span at least three point spacings** (`min_tau`, in the
axis's units; `min_tau=0` lifts it; the owner, 2026-11-28): a fit pressed against the bound
(`fit.at_bound`) is kept but is not the default. **The user's model:** `comparison.choose('linear')`,
`burn.choose('fwhm', 'linear')` or `exp.burn(15, choose={'fwhm': 'linear'})` takes the change time (and the
limit) from that model; `choose(None)` goes back to the criterion's.

A first frame more than 5 σ and 20 % from the median of the next three (intensity, FWHM) is
flagged, not left out (#188): `burn.first_frame` holds `{quantity: {'ratio', 'z', 'with', 'without'}}`,
the last two the linear change over the burn (change, σ) with every frame and without the first, and
`burn.notes` says it. `lss_core.burn.first_frame_check(x, y, sigma, span)` checks any series.

**The scatter against counting** (#716, the owner, 2026-12-16): `burn.block_residuals('intensity')` fits straight
lines through windows of 6 frames sliding by one (`n=`, `step=`; the owner's choice; `step=6` gives back-to-back
blocks) and returns, per (window, frame), the `residual` with the frame's counting error `sigma` (and
`sigma_residual`, the residual's own error after the fit; `index` gathers one frame's entries), the pooled
`ratio` = χ²/dof with its `range` for counting alone (for overlapping windows the exact law of the correlated
sum, not the plain χ² law), and `factor` = √ratio (`summary()` gives one line).
`lss_core.trends.block_residuals(t, y, sigma)` does any series.

## Reflectivity patching and uncertainty (2026-11-22)

```python
from lss_core import patching, absorbers
r = exp.reflectivity([6, 7, 8, 9], errors='budget')
scans = patching.scans_from_reflectivity(r)            # each scan's Qz, net signal, error
res = patching.chain(scans)                             # joint fit at each join (order 4, R/R_F, 2 points either side, the guard ladder)
[(j.factor, j.err, j.chi2 / j.dof, j.flags) for j in res.joins]
res.phi, res.Sigma                                      # each scan's log factor to the first, and their covariance
st = res.stitch(scans)                                  # every point on the first scan's scale
st.sigma_total(), st.covariance('log')                  # per-point error with the factors'; the N x N covariance
prior = patching.known_steps(absorbers.calibrated(10.0), [41, 31, 24, 18])
res = patching.chain(scans, prior=prior, monitor_ratios=[1.005, 4.35, 1.32])   # foil prior where it applies
```

`patching.interp_factor`, `coincident_factor` and `global_fit` are the
alternatives the survey compares (`tests/tools/ref_patch_survey.py`,
hand-off 08). **`global_fit` is experimental:** it has no guard ladder and
applies one χ² inflation to every join, so where one window cannot follow
the curve that join is biased and every join's error is inflated (−3.4 %
and about ten-fold on a 100 Å film at NX steps; `docs/reports/patch_demo.md`,
figure 2). Nothing in the reader calls it; use `chain` (with `prior=` for
correlated foils). `lss_core.uncertainty` holds the method-free pieces
(`chain_covariance`, `steps_to_phi`, `combine`, `total_sigma`,
`stitched_covariance`, `pulls`). The legacy patch and export are
unchanged.

The stitched output's step errors are, by default, a parametric bootstrap of the whole guard (#374,
2026-12-08): the rung the guard picks follows the noise, and the chosen fit's own error misses that. About 1 s
a patch of 4 scans. `exp.reflectivity(..., step_error='sandwich')` (or `LSS_READER_STEP_ERROR=sandwich`) gives
the fit's own error, as before; `r.settings['step_error']` says which, and `r.covariance()` replays it.

### Exporting the covariance for model fits (2026-11-22)

```python
r = exp.reflectivity([6, 7, 8, 9], errors='budget')
r.save('dppc')                                   # unchanged: dppc_ref.txt, dppc_rrf.txt
r.save('dppc', covariance='sidecar')             # + dppc_ref.cov.json, dppc_rrf.cov.json (the files byte for byte)
r.save('dppc', covariance='contract')            # hand-off §2.5: error column √diag C + sidecars + *_legacy.txt
r.save('dppc', covariance='contract', method='stitched', combined=True)   # points as measured; + dppc_ref.json (§2.6)
ref, rrf = r.covariance()                        # CovData of the patch r was made with (r.method: 'joint' by default)
                                                 # .take/.cut/.scale/.average/.concat; methods 'legacy', 'corrected', 'stitched'

from lss_core import gls
sc = gls.load('dppc_rrf.cov.json')               # refuses what XModFit refuses (hand-off §2.3)
d = np.loadtxt('dppc_rrf.txt'); assert not sc.match_problems(d[:, 0], d[:, 1])
fit = gls.fit(sc, model, p0)                     # model(q, *p) -> R/R_F; log space, free overall scale
fit.params, fit.errors, fit.chi2 / fit.dof, fit.shifts['stitch']     # shifts: each scan's fitted level error
gls.fit(sc, model, p0, mode='diagonal', yerr=d[:, 2])   # the same fit with the file's errors, to compare
gls.chi2(sc, model_curve)                         # GLS chi2 of a curve (Woodbury)
sc = gls.load('dppc_rrf.cov.json', optional=('between_scan',))   # #375: + the step error between scans
```

The between-scan step error (DATA_NEEDS 17c) is never folded into the sidecar's `stitch` term: it is the
optional term `between_scan` under `optional_terms` (#375), with its steps, their 95 % values and the table in
its provenance. Made with `between_scans=True`, the reduction used it: `stitch` is Σ without it and the term
says `applied: true`. Without, `stitch` is Σ and the term is only offered (`applied: false`). A fitter switches
it on with `gls.load(..., optional=...)`; XModFit ignores the key.

Without Experiment: `covariance_export.tracked_chain(per_scan, order,
drops, factors, method)` (the patch replayed: 'joint' or 'legacy'),
`corrected_chain(...)`, `joint_covdata(...)` (stitched points), then
`finish(cd.covdata(), qc, qoff, norm_factor, rrf)` and `save(name, ref,
rrf)`. Why and what it changes: `docs/reports/downstream_covariance.md`.

## Cuts (2026-11-18)

    cut = exp.cut([1, 2], 'Pix H', (90, 110))            # one cut per frame
    cut = exp.cut([1, 2], 'Q H', (0.005, 0.02), summed=True)
    cut.save('dppc_')      # dppc_S# 1_F# 0_cut.txt ... or dppc_S# 1_sumcut.txt
    cut = exp.cut([7], 'Q V', (-0.005, 0.005), axes='beta-alpha')   # diffuse: I vs beta - alpha (F97)
    cut = exp.cut([7], 'Pix V', (90, 104), axes='beta')            # or 'Qz'; horizontal cuts: axes='Qxy'
    from lss_core import cuts
    cuts.covered_range('Q V', geometry, (487, 195))   # the Qxy the detector covers (geometry: cuts.Geometry)
    cuts.centred_range('Q V', geometry, 10)           # a band of 10 columns either side of the beam

Directions as the window lists them: 'Q H', 'Q V', 'Pix H', 'Pix V';
`axes` 'Pixels', 'Angles' or 'Q' for the pixel cuts, or for any cut a
diffuse-cut axis (F97, 2026-11-24): 'beta', 'beta-alpha' (α from Qz),
'Qz' for vertical cuts and 'Qxy' (exact) for horizontal ones; the
intensities are the cut's own, the x axis converted from its pixels. Frames are divided by
the monitor and multiplied by `absfac` (a number or
`absorbers.calibrated(10.0)`) first. `points`, `errors`, `monitor_gain`, `per_photon`,
`distance` and `db_pos` (typed geometry), `pinhole`, and the bad-pixel
settings work as in the window. A background can be subtracted (`background=`, below).
Exporting a cut in the window writes this call.

A cut with a background (#399 (the issue that makes every experiment of the layout work), part 4: GIXOS & diffuse; as the window's Line/Area Cuts with a background):

    cut = exp.cut([1], 'Pix V', (43, 51), summed=True, background={3: [0, 1]},
                  background_factor=1.0, ignore_negative=False)
    from lss_core import cuts
    text = cuts.script('dppc', [1], 'Pix V', (43.0, 51.0), axes='beta-alpha', background={3: [0, 1]})

Each normalised frame has `background_factor` × B taken out (B the averaged background frames, as the window's
background image), the variance is σ² + factor² σ_B², the budget model's monitor terms of B join with the sign
−factor, `ignore_negative=True` sets negative differences to 0. `background`: {scan: [points]} or None. As in the
window, a cut of pixels a–b sums a to b, both ends included (since the fix of #605, the bug report that it summed a
to b + 1).
`cuts.script(...)` writes the recipe of such a cut, every keyword named, which `lss_core.live` remakes; no
`points=` (a series that grows).

## GIOXS profiles and the diffuse band (#399 part 4, 2026-12-12)

    g = exp.gioxs([1, 2], background={3: [0, 1, 2]})         # the window's GIOXS dialog, all frames one group
    g = exp.gioxs([1, 2], band=(43, 51), aveframe=4, avepoint=3, errors={'mode': 'budget'})
    g.save('dppc')                                           # the window's _frame<a>-<b>_gio.txt and _bg_gio.txt
    f = exp.gioxs_frame([1, 2])                              # the mean frame, direct beam, default band, per-frame info
    t = exp.diffuse_track([1, 2], band=(43, 51), background={3: [0, 1, 2]}, time='clock')
    t.t, t.y, t.sigma, t.sigma_frame, t.shared, t.compare    # the trend verdict: t.compare.summary('s')

`gioxs` reduces as the main window's GIOXS dialog (`lss_core.gioxs`, moved from `MainWindow.pilGioxsRun`; the golden
test pins the numbers): each frame normalised as `cut` does, grouped `aveframe` at a time (None: all in one group),
each group's mean frame summed over the columns `band` (both ends included; None: the direct beam's column ± 4),
the background's profile taken out (empty or None: nothing), `avepoint` neighbours averaged with exact errors. The Qz
axis is the header's distance, as the window. The background's profile is summed on the sample's rows and given the
sample frames' Qz (their incidence, distance and direct beam, whatever incidence the background records), so it is
taken out pixel row by pixel row, in the window too (since 2026-12-12). It returns a `GIOXSResult` (`.save`, items
for the workbook, recipe by `gioxs.script`, which names every keyword: `absfac`, `monitor_gain`, `per_photon` and
`db_pos` too); `progress=` is an `lss_core.progress.Progress`, which `cut(progress=...)` and
`gid_background(progress=...)` also take (checked before each frame is read). The profile's errors leave out the budget model's
monitor term, as the window's (`docs/UNCERTAINTY.md`).

`gioxs_frame` returns a `MeanFrame`: `image`, `error`, `beam` (column, row), `band`, and `frames` (scan, point, Qz, Monc
and absorber of each). `diffuse_track` returns a `Track`: per frame the cut with the background taken out, summed over
`band` (`direction` 'Pix V' columns or 'Pix H' rows; None gives the GIOXS band, vertical only), `t` in seconds by the
clock (`time='clock'`) or the counting time (`'exposure'`), `sigma` exact, `shared` the background's part of it,
`sigma_frame` without it, and `compare = trends.compare(t, y, sigma_frame)`. Its recipe is `gioxs.track_script`, and
`lss_core.live` remakes both.
## Pinhole GID (2026-11-18)

    import sys; sys.path.insert(0, 'tests/tools')
    from pinhole_frames import frames_for          # frames from a SPEC file, as the window reads them
    from lss_core import pinhole
    frames = frames_for('sample_data/NX_school/2026sep/20260923', [11])
    two_theta, beta, I, sigma, info = pinhole.level_map(frames, 15, 486)

`level_map` bins every usable column at its own 2θ (one Qz level);
`info` holds the column response, the scan factors, counts used and frames
per bin.

## GID maps (2026-11-19)

    from lss_core.gid import GIDParams
    gid = exp.gid([11, 12])                                  # pinhole geometry, as the window
    old = exp.gid([11, 12], params=GIDParams(pinhole=False)) # the legacy 3-column patch
    gid.save('dppc', axes='Angles')                          # the window's three "Save GID" files
    q = gid.products('Q')                                    # x, y, data, err, h, v, vc as plotted

`products` is made once per axes and kept (#399 part 3), so its arrays come back read-only: copy one before changing
it in place (`d = q['data'].copy()`).

The window's "GID Patch" (`relax=True`: "GID Patch Relax", the larger Q
grid), with the GID worksheet's settings in `params` (every field of
`GIDParams`; `columns` is the window's H slit field). `points`, `db_pos`,
`errors` (legacy patch only) and the bad-pixel settings as for cuts.
Distance from single frames: `from lss_core import gid, pinhole;
level = gid.pinhole_frames(exp.gid_frames([11])[0], gid.GIDParams())[0];
cal = pinhole.calibrate_distance(level)` (`cal.distance_mm`, `.error_mm`,
`.reliable`, `.why`), then `GIDParams(pinhole_distance_mm=cal.distance_mm)`.
`lss_core.gid.pinhole_patch(frames, params, workers=None)` (what `exp.gid` calls) maps the Qz levels on threads
(`workers`, else `LSS_READER_WORKERS`, else the CPU count; 1 runs them in turn); the map, the log and any error do
not depend on it (#398). `GIDParams(response='physical')` computes the response from the geometry and
a Gaussian beam (`beam_fwhm_um`, `beam_centre_mm` fitted unless given;
`gid.info['levels'][k]['physical']` holds the beam found), and
`GIDParams(apply_joins=False)` leaves the data as collected (factors only in
`gid.joins`, each with `applied`). `GIDParams(response='beam')` fits the pinhole response along the beam axis
instead of per column (for a narrow beam); `gid.info['levels'][k]` then has
`beam` (profile, centre and FWHM on the sample, mm) and, always,
`two_theta_resolution_deg`. Since 2026-12-07 (#500) one profile is fitted on all Qz levels at once
(`beam_levels='shared'`, `lss_core.pinhole.shared_beam`; `beam['shared']` True): a level of few frames (a
scan that stopped early) cannot tell its own light from its scattering. `GIDParams(beam_levels='each')`
fits each level's own, as before (`gid.BEFORE_500`, what a recipe that does not name it remakes with). `GIDParams(unmatched_levels='unscaled')` (a
stopgap, 2026-11-26) joins a level that shares no β with the levels below as
collected instead of refusing; `gid.unscaled_seams` lists each such seam (β gap,
the intensity ratio across it) and `gid.save` then writes a `#` line saying so
(tradeoffs: `docs/studies/gid_unscaled_seams/summary.md`). `gid.joins` is the worksheet's join table, `gid.levels` its level list,
`gid.info` the pinhole details. `GIDParams(join_method='joint')` (#263, an option) refits every scan's and level's factor at once on the map's (2θ, β) cells instead of the chain of pairwise joins; `gid.info['join']` then has `scan_factors` and `joint` (its χ², per cell and summed per 2θ bin: `chi2_2theta_dof` well above 1 says the levels' ratio drifts along 2θ, C88). "Save GID" writes the equivalent call to
the Script pane; running it writes the same files byte for byte (both
geometries, both axes, relaxed grid, typed columns, some frames:
`tests/test_gid_script.py`). Background frames (#469): `exp.gid(scans, background={11: [0]},
background_factor=0.5, monitor_gain=True, errors=...)` takes the frames' background out as the window does
(#466: raw counts minus factor × M / (a · gain) × B, the variance N + k²σ_B²); B is
`exp.gid_background({11: [0]}, ...)`, the window's background image (each frame per its monitor, absorber factor
`absfac` and Monc gain, averaged). `absfac`, `monitor_gain`, `per_photon` and `errors` say how the frames were
normalised; "Save GID" writes them (`tests/test_gid_background_frame.py`). Window and script share `lss_core/gid.py` (the joins,
`calArea`, the map products and the save were moved there unchanged).

## Multi-element detectors (2026-11-19)

    flu = exp.fluorescence(scans, window=(5.1, 5.4))               # all elements summed (EXAFS)
    flu = exp.fluorescence(scans, window=(5.1, 5.4), channels=[4])  # one element (XFNTR: the central one)

Per-point MCA files of a multi-element detector hold one block per element
(`#@CHANNEL`); `channels` selects the elements summed into one spectrum per
point (`exp.spectra(scans, channels)` gives them). Single-element files
are not affected.

## Merging fluorescence points (2026-11-19)

    flu = exp.fluorescence([2, 3, 4, 12, 13, 14], window=(5.6, 7.2))
    flu.merge()                    # default window: 0.1 × the Qz grid step
    flu.merge(0.03, x='qz')        # or a typed window, as in the window's Merge dialog
    flu.save('out', x='qz')

The window's Merge: points closer than the window on the x axis are
merged with weights y/σ² (total counts over total monitor). On the Qz axis
the Qz jitter (3e-5 1/Å) is added to the errors. Choose scans of one run,
wavelength, sample and signal shape; the reader does not check.

## EXAFS output (2026-12-01, F36, #150)

    from lss_core import exafs
    r = exafs.exafs(exp, [12, 13], window=(6.2, 6.6))    # the line's window, keV; all elements summed
    r.merge().save('scans_12_13.dat')                   # Athena / Larch read it as a column file

Per point of an energy scan: the incident energy (eV, the MCA block's `#Energy`), I0 (the monitor,
gain-corrected), IF (the line's counts × real/live time × the absorber factor) and mu = IF / I0 with its
error. `merge` adds scans as ΣIF / ΣI0 at equal energies. The absorber factor is taken at each point's
energy (the foils' transmission changes along the scan; `absorbers='scan'` for one factor, as
`fluorescence`). Edge, pre- and post-edge lines, normalisation and χ(k) are Athena's or Larch's.
Since 2026-12-08 a point whose monitor counted below 2000 counts per second of its real time is left out,
and `r.notes` says how many (`exafs.MIN_MONITOR_CPS`; the owner: "if monc is below 2000 cps then don't
bother with that data"); `min_monitor_cps=0` keeps them.

Since 2026-12-09 points where the monitor and the detector disagree are left out too (#531). The witness is
the elastic scatter over the monitor, which stays level where the sample saw what the monitor saw.
`monc_level` picks the tests (`exafs.MONC_LEVELS`):

| level | leaves out |
|---|---|
| 0 | nothing |
| 1 | a monc drop (5 % below its neighbours' line) whose witness stands more than 4 sigma off its neighbours |
| 2, the default | 1, and a witness more than 10 % off a line through its side of the edge (a slow drift, often at a scan's end) |
| 3 | every monc drop, and a witness more than 5 % off that line |

    r = exafs.exafs(exp, [12], window=(6.2, 6.6))        # level 1, the default
    d = r.doubt[12]                                      # per point: energy_kev, d_monc, step (sigma), drift (ln)
    r1 = r.recut(1)                                      # another level, without reading the scan again
    r7 = r.recut(2, drift_cut=0.07)                      # the drift's cut at 7 % instead: the bar
    out, why = d.out(2, drift_cut=0.07)                  # which points that leaves out, and why ('step', 'drift', 'drop')

`r.notes` says how many points each scan lost, and why. `fitted` fits the doubtful points with the rest (their
spectra are sound; only the monitor they are divided by is off) and leaves them out after, so its `recut` does
not fit again.

The line fitted instead of summed (2026-12-08):

    fam, edge, line = exafs.edge_line(8.98)             # ('Cu K', 8.9789, 8.0478): the main line (Ka1 or La1) of the nearest K or L3 edge
    r = exafs.fitted(exp, [12], window=(line - 0.275, line + 0.275), line_kev=line)
    r.save('scan_12_fit.dat')                           # the same columns; IF is the fitted area

Each scan's spectra go through the window's Fit lines as one series (its defaults; `background='linear'` or
any `fit_lines` keyword over them), and the area is put on `exafs`' scale, the absorber factor at each point's
energy. The fit takes the background under the line out, which the window sum keeps. `r.notes` names any
fallback (#407), points left out, and an aborted point with no count in the window, without which the scan is
fitted again (with it, Fit lines raises). Every energy scan of a file at once, with pages of their curves:
`python tests/tools/exafs_batch.py --spec FILE --out FOLDER --workers 4` (`docs/notes/2026-12-08-exafs-fit-lines.md`).

## The monitor rule for every technique (2026-12-12, #601)

The rule of "EXAFS output" generalised (`lss_core.monitordoubt`; the owner, 2026-12-12: "monc/monp should always be
used too", "level 2 as default, with global preference settable (thresholds, thresholds used)", "both monc/monp and
detector witness each have their known bad behavior that flags points. hardware changes have to be accounted for
(mostly slits) for monc/monp"). Two witnesses, each flagging its own known faults:

| witness | test | leaves out (level) |
|---|---|---|
| Monc/Monp (Monp upstream of S1) | `ratio` | Monc 3 % and 4 sigma off Monp's line at a point (1: the detector confirms; 2: unless it vetoes; 3: all) |
| | `ratio drift` | Monc/Monp 10 % off a line through its segment (2: unless the detector vetoes; 3: 5 %, all) |
| | `beam` | the beam itself (Monp) changed 10 % mid-count (2), 2 % (3) |
| | `glitch` | a beam change at one energy in several scans of a set: every scan's point there (2) |
| | `off` | Monc below 2000 counts/s (1) |
| the detector (the elastic over Monc; a reflectivity scan's background boxes) | `step`, `drift`, `drop` | #559's, as above |
| | `spike` | the witness alone 10 % and 4 sigma off at one point, Monc and Monc/Monp level (2) |
| | `empty` | no count where the monitor counted (1) |

The detector **confirms** a Monc/Monp flag where it stood off the other way (Monc read low, the detector over Monc
reads high) and **vetoes** it where it followed Monc (the beam moved on S1); it decides only where its scatter is a
quarter of the flag or less. The lines are drawn within **segments** that break where the hardware changed between
scans (a slit blade of S0-S4, the Monc gain, the absorbers): a change there flags nothing. A scan of a motor that moves
the beam path upstream of Monc (a slit, the deflector, a mirror, the energy) is an alignment scan and is not judged.

    from lss_core import monitordoubt as md
    rep = exp.monitor_doubt([31, 32, 33])                # report only: each scan's Doubt
    rep.left_out()                                       # [(scan, point index), ...] at the level set
    rep.reasons(3)                                       # {(scan, point): 'ratio' | 'beam' | ...} at level 3
    rep.notes()                                          # one sentence per scan
    s = md.Settings.from_prefs({'level': 1, 'tests': ['step', 'ratio', 'beam'], 'ratio_step': 0.05})

    flu = exp.fluorescence([31], monitor_doubt={})       # XFNTR: its points left out, flu.doubt_notes says why
    ref = exp.reflectivity([6, 7, 8, 9], monitor_doubt={})   # before the patch, as masked points (not the legacy patch)
    gid = exp.gid([137], monitor_doubt={})               # the frames of the points left out are not used
    b = exp.burn(12, monitor_doubt={})                   # a flux change is not read as burn (P30)
    r = exafs.exafs(exp, [12], window=(6.2, 6.6))        # EXAFS: on by default, as since #559; Monp from the SPEC file

`monitor_doubt` takes the preference's dict (`{}`: the defaults, level 1 since 2026-12-15, level 2 before) or a `monitordoubt.Settings`. In the
reflectivity, fluorescence, GID and burn reductions `None` (the default) does not apply the rule, so a recipe written
before keeps its result; the window passes the preference `monitor_doubt`. EXAFS applies it by default (#559).

## The MCA elements one by one (2026-12-10, #570)

The owner, 2026-12-10: "fit the sum as best as we can (don't hold parameters fixed, such as location), then use
that as a seed to fit the elements, but also don't hold the elements fixed. Perhaps share the sum's background
fit with the per element and consider holding that."

    flu = exp.fluorescence([12], window=(4.5, 5.5), elements=True)   # the sum as always, and each element alone
    flu.elements['numbers']                     # [1, ..., 7]; flu.elements['spectra'][e][k]: element e at point k
    fit = flu.fit_elements()                    # rows: [frame, qz, energy, I, dI], I the elements' areas added
    fit.total[k], fit.each[e][k]                # the sum's fit and each element's at point k (peaks.FitResult)
    fit.flags[e][k], fit.point_flags[k]         # where a number leans on the pull or ends at a bound
    flu.fit_elements(background='held')         # 'own' (default), 'scale', 'held'; prior_kev=None: no pull
    tau = flu.scan_tau()                        # after fit_elements: the scan's own pile-up tau (#421), a check
    tau.tau_s, tau.sigma_tau_s, tau.flagged     # read from the elements' shares; flagged where 0.85 +- 0.12 us fails

At every point: the sum's line, one Gaussian on a straight background, with its height, centre, FWHM and
background all fitted (Poisson maximum likelihood, started from the series fit that Fit lines makes); then each
element's line, started from the sum's, all free too. The background is each element's own straight one
(`'own'`), the sum's times a free scale (`'scale'`), or the sum's times the element's share of the side bands,
held, its error carried into the areas (`'held'`). A soft pull of 15 eV on the centre and on the FWHM
(`prior_kev`) keeps a weak or absent line (below an edge) from running to the window's ends; where the line
stands it moves nothing. `dt_factors`, elements x points (`lss_core.mcaelements.ElementSpectra(...).dt_factor.T`),
weights each element by its counted events. `elements=True` leaves the sum's numbers as they were;
`fit_lines` afterwards gives its own rows back. The method is lss_core.fitcore.elements, mastered in
xrf-fitbench (#50).

The rows' areas are on Fit lines' scale. On the owner's two real energy scans of the 7-element detector, the 7
areas added equal the sum's line fitted free at the same point (median within 0.05 of an error), and they lie
above Fit lines where the free width grows with the rate (Fit lines holds the series' width) (C135). One scan, or
every escan of a file, beside Fit lines, with a figure: `python tests/tools/fit_elements_scan.py --spec FILE
[--scan N] --out FOLDER` (Tools > Fluorescence).

## Per-point times (2026-11-19)

    t = exp.point_times(11)
    t.format          # 'new' (Tstart, Tend), 'old' (Epoch) or 'none', from the #L line
    t.start           # Unix s when each point's counting began (old files: #D + Epoch differences, ~1 s)
    t.end, t.overhead # new files only: Tend, and Tend - Tstart - Seconds
    t.since_series    # s since the macro started (new: Tstart - SeriesT0; old: from the inferred series' first #D)
    t.notes           # how each was obtained

Old files: the scan's #D is the anchor and Epoch only spaces the points
(Epoch's base is wrong; #E + Epoch is never used). #D is local time; its
zone comes from the file header's #E/#D pair (UTC−5 on the NX file).
Missing columns are noted in `t.notes`, never an error.

## What every reduction divides by (2026-12-27, #921)

    ref = exp.reflectivity([6, 7, 8, 9], divide_by='Monp')
    gid = exp.gid([11], params=dict(normalise='absorbers', gain=True), divide_by='time')
    flu = exp.fluorescence([1, 2, 3], window=(5, 7), divide_by='none')

`divide_by` (`lss_core.divisor`) on `reflectivity`, `gid`, `gid_background`, `cut`, `gioxs`, `gioxs_frame`,
`gisaxs`, `gisaxs_frame`, `gisaxs_cut`, `gisaxs_track` and `fluorescence`: `None` or `'Monc'` (the default, every
number as before), `'Monp'`, `'time'` (counts per second: a Pilatus frame's Seconds column, an MCA spectrum's own real
time) or `'none'` (counts). `monitor_gain` then means the gain of what is divided by (Monp's from `#M Monp Gain`, which
no file read so far records), and `per_photon` needs Monc. The counting time and nothing carry no error of their own,
so the monitor's part of the error drops, and `errors='legacy'` refuses them. The absorbers, an MCA's real/live and the
monitor rule (Monc against Monp) are as before. `GIDParams.gain=True` multiplies each GID frame by its divisor's gain
(False by default, as collected). A recipe names `divide_by` only when it is not Monc. The Experiment layout passes the
Monitors tab of its norm badge's dialog to every experiment (`expgui.divide`); Alignment's `exp.curve` keeps its own
`monitor=` column, never divides a column by itself, and takes a Seconds column as exact. Where the curve keywords
cannot say the setting (per photon without Monc's dark rate, #961), the layout's Alignment recipe writes them at
their defaults and names the object: `exp.curve(3, 'L', 'Pilatus', monitor='Monc', monitor_gain=True,
per_photon=False, fit=True, absorbers_out=False, pre=PreReduction(by='photons', photons_dark=False))`.

Every other path takes it too (#921 round 2; the owner: "No exceptions"): `burn` (with `monitor_gain`, `per_photon`,
`absfac`, `absorbers_out`), `burn_fluorescence` and `dynamics` (`divide_by`, `absfac`, `monitor_gain`, `per_photon`;
`dynamics.recipe` writes them when given), `exafs` (I0 is the divisor; `per_photon=True` at each point's own energy;
its beam checks and the monitor rule's witness keep Monc), `diffuse_track`, `gid_views` and `timeline.build` (the
sample-height fits). `dose.height_scan_data(monitor=None)` gives the counts. The dose and `beam_width` keep theirs
(Monc's photons; the slit scans' counts as recorded).

The absorbers out (the layout's absorbers badge, on by default):

    ref = exp.reflectivity([6, 7, 8, 9], absorbers_out=True)    # each scan's rows x 1/T(n); R the same (I57)
    c = exp.curve(5, 'Sample_H', 'Pilatus', monitor='Monc', absorbers_out=True)   # a detector's column x 1/T(n)
    img, tth, beta = exp.gid_view_image(view, absorbers_out=True)

`absorbers_out` on `reflectivity`, `curve`, `burn` and `gid_view_image`, which keep the absorbers in by default; the
reductions that take them out by default (`gioxs`, `gisaxs`, `cut`, `fluorescence`, `exafs`, the tracks and runs) keep
`absfac` (1 keeps them in). `curve` corrects a column only when it is not a monitor (`Mon*`), Seconds, Epoch or time,
from the scan's Absorber column where it has one, else its #A. `ref.settings['absorbers_out']` says so.
`gid_view_image(view, pre=pre)` also multiplies the frame by its divisor's gain or per incident photon
(`Experiment._scan_gain`, as every reduction's frame; #961), `view` listed with the same divisor
(`gid_views(scans, pre=pre)`); with the keywords alone it stays per monitor count, no gain, as before.

## Photons per second (2026-11-18)

    from lss_core import flux
    best, low, high, flags = flux.photons_per_second(counts, seconds, 10.0, 5e-6, lane='MonC')

Photons/s at the ion chamber's exit plane (xray_fluxor hand-off, route D);
`flags` lists what was assumed (dark 0, 24.9 °C, 98.99 kPa unless given).

## Sample-height scans and the sample timeline (2026-11-24)

    from lss_core import timeline
    from lss_core.fitcore import peaks
    from lss_core.experiment import Experiment
    exp = Experiment('20260923')
    sc = exp.scans[10]
    x = sc.columns[next(iter(sc.columns))]                 # Sample_H, mm
    f = peaks.fit_super_gaussian(x, sc.columns['Pilatus'], sc.columns['Monc'])
    print(f.summary('µm', 1000.0))     # FWHM 81.07 ± 0.53 µm, p 3.38 ± 0.082 (χ²/dof 3.1; Gaussian 28)
    tl = timeline.build(exp)
    tl.of_kind('set-zero')             # 'set Sample_H 0: new sample?' after scan 4
    tl.steps                           # sx moves between scans, from #P
    tl.heights                         # every sh scan with its fit

`fit_super_gaussian` (F78) fits A exp(−|(h − h0)/w|^p) + b; FWHM =
2w(ln 2)^(1/p), p = 2 a Gaussian, larger p flatter. It refuses a scan with
no reflected beam. `timeline.build` (F83 phase 1b) gives scan spans
(start, end, kind), events read from the file's dated `#C` lines (`set`
resets, aborts, macro files), SPEC session restarts, gaps, motor steps,
sh scans with their fits, and the mnemonic table (sh → Sample_H). Times
are Unix seconds (UTC). Research: `docs/gui/timeline/research.md`.

Notes on the timeline are workbook Saved rows of kind `note`:
`timeline.note_item(t0, label, text, scans, event, answer)` gives the
`Workbook.add_result` keywords, `timeline.notes_from_rows(wb.results('note'))`
reads them back, and `timeline.answers(notes)(event)` gives the latest
answer to a "set sh 0: new sample?".

## Comparing saved curves (2026-11-24)

    from lss_core import compare, workbook
    wb = workbook.Workbook('20260923_reader.xlsx')
    curves = compare.order(compare.entries(wb), 'time')      # or 'series', 'sx' (pass positions={scan: sx})
    q, r, s = compare.ratio(curves[0].data, curves[1].data)   # the second over the first, on the first's Qz

`entries` reads the saved reflectivities (label 'R', or 'R/RF') with their
data. `ratio` interpolates the second curve in log R against log Qz and adds
the relative errors in quadrature.

## A run of GID and MCA scans over time (F115, 2026-11-28)

    from lss_core import dynamics
    from lss_core.fitcore import peaks
    from lss_core.experiment import Experiment
    exp = Experiment('20260923')
    line = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(5.6, 7.2), centres=(6.4,))
    run = dynamics.run(exp, range(40, 80), mca_options=line, dose='photons')
    area, err = run.tracks[0].value('area')        # also 'height', 'centre', 'd', 'fwhm', 'coherence'
    run.t_gid, run.t_mca, run.line                  # minutes since the first exposure; the line's area ± error
    run.save('dyn')                                 # dyn_dynamics.txt: one row per exposure in time order

`run` sorts the scans into GID steps (Pilatus frames at Det_Th above 2°) and
MCA steps, and lists the rest in `run.skipped`, Det_Th maps and XFNTR scans
among them (they move the geometry). Without `mca_options` it fits the
strongest line of the summed spectra, and a line it cannot find is NaN with
a note in `run.notes`. Every GID frame's line cut
is summed over the run's signal rows, and the peaks of the run's mean profile
are followed frame by frame (`fit=` a `peaks.FitOptions`). Every spectrum's
line is fitted as "Fit lines" does (`mca_options=`). `run.spread(5)` gives
the five frames the tab's line-cut panel shows by default.

`exp.dynamics(scans, ...)` is the same call on the file (#399 part 3), the form a run saved from the Experiment layout
keeps as its recipe (`dynamics.recipe(scans, fit=..., dose=...)` writes it, `lss_core.live` remakes it);
`dynamics.workbook_items(run, shape)` are the workbook items the window's Save of Dynamics writes.

## Confidence intervals near a boundary (Feldman and Cousins, 2026-12-01)

`lss_core.fitcore.confidence` gives intervals that turn by themselves from an upper limit into a two-sided interval as
a signal grows, and cover at their stated level. It follows Feldman and Cousins, Phys. Rev. D 57, 3873 (1998);
`docs/notes/2026-12-01-feldman-cousins-in-code.md` says what is checked against the paper.

    from lss_core.fitcore import confidence as fc
    fc.gaussian_interval(x0, 0.95, sigma=s)          # (µ1, µ2) for a measurement x0 ± s of a mean ≥ 0
    fc.gaussian_upper_limit(-0.4, 0.95)              # 1.58: an upper limit, never empty, for an unphysical x0
    fc.gaussian_intervals(values, 0.95, sigma=errs)  # many at once
    fc.poisson_interval(n0, b, 0.90)                 # n0 counts on a known background b (Tables II-IX)
    fc.poisson_sensitivity(b, 0.90)                  # the mean upper limit with no signal (§VI)
    fc.gaussian_gof(x0), fc.poisson_gof(n0, b)       # P(as low or lower | no signal): below 1 %, distrust the data
    # any model: simulate(theta, rng) -> data; statistic(data, theta) = -2 ln R, best fit physical (Eq. 5.4)
    fc.mc_region(thetas, data, simulate, statistic, cl=0.90)   # the accepted parameter points (Eq. 5.7)

Quote the measured value and its error beside the interval (the paper's §VII), and the sensitivity when fewer
counts are seen than the background predicts.

## Compressing the frames of a folder, losslessly (2026-12-11, #581)

`lss_core.tiffpack` writes a copy of a folder in which every TIFF frame is compressed with Deflate inside the
TIFF, under the same file name. Every other file (SPEC, MCA, logs) is copied as it is, so the reader opens the
copy like the original. The source is never changed. A 100K frame shrinks to about 3 % of its size and a 1M frame
to about 8.5 % (`docs/notes/2026-12-11-frame-compression.md`).

    python -m lss_core.tiffpack SOURCE_FOLDER DESTINATION_FOLDER

    from lss_core import tiffpack
    s = tiffpack.copy_tree(src, dst, workers=4, progress=lambda done, total, s: ..., stop=event)
    print(s.text())            # files compressed, copied and copied as they are; GB before and after
    tiffpack.verify(original, compressed)       # '' when exact: every tag byte for byte, Pillow's pixels and
                                                # images.read_pilatus's values

- Each frame is checked before its copy takes the real name.
- A frame that fails the check is copied as it is and listed in the summary and in `dst/tiffpack_manifest.csv`.
  So are frames already compressed, and TIFFs the writer does not handle (several images, tiles, BigTIFF).
- Run it again after a stop: files already in the manifest, with the source unchanged, are not done again.
- A destination inside the source (or the reverse) is refused, and so is a file in the destination that is not a
  copy of its source. Nothing is overwritten.

## GISAXS maps and cuts (#399 part 5, 2026-12-15)

    m = exp.gisaxs([5, 6])                                   # the window's "Show GISAXS": the q map of the frames, Sum All
    m = exp.gisaxs([5], distance=2200, db_pos=(97, 120), pinhole=False, background={7: [0, 1]})
    m.qxy, m.qz, m.data, m.error                             # the map on its (Qxy, Qz) grid, 1/Angstrom
    c = exp.gisaxs_cut([5, 6], 'H', (0.02, 0.05))            # a qy cut: along Qxy, the band a Qz range, both ends included
    c = exp.gisaxs_cut([5, 6], 'V', (-0.01, 0.01))           # a qz cut: along Qz, the band a Qxy range
    c.data                                                   # (N, 3): the axis, the band's sum, its exact error
    f = exp.gisaxs_frame([5, 6])                             # the frame before the q map (no triangulation), with its geometry
    t = exp.gisaxs_track([5, 6], 'H', (0.02, 0.05), time='clock', background={7: [0, 1]})
    t.t, t.y, t.sigma, t.position, t.position_sigma, t.compare

`gisaxs` reduces as the main window's Show GISAXS (`lss_core.gisaxs`, moved from `MainWindow.showPilGISAXS`; a golden
pins the numbers): each frame per Monc with the absorber factor and gain, several summed as Sum All (the counts and
monitors summed, normalised once), the geometry from the SPEC header (`distance` in mm and `db_pos` (column, row) when
typed) and `pinhole=True`, as the window's box: the horizontal angle takes the S4-S5 pinhole distance above Det_Th
1 degree and the sample-detector distance below it, as `cut` does (#682, the owner's choice of 2026-12-20, provisional;
before, the map took the pinhole distance at every Det_Th). `raw_counts=True` (the window's preference `gisaxs_raw_counts`) gives the
raw counts, their mean when summed, read with `pre`'s flat field and bad-pixel pass like every frame, and refuses a `background` (a background is subtracted per Monc). The same numbers, bit for bit, come from `pre=PreReduction(by='none', absorbers=False)`, which also takes a background: the Experiment layout passes that for the norm badge's counts with the absorbers badge off and no longer uses `raw_counts` (2027-01-01); an empty or None
background means none. `points` ({scan: [points]}) uses only some frames; `progress=` is an `lss_core.progress.Progress`,
checked before each frame. The map's `error` per cell is the pixels' sigma regridded linearly, as the window's.

`gisaxs_cut` sums every bin of the band, both ends included (as `cut` since #605), with the exact error from the regridding's
weight matrix: neighbouring cells share pixels, so their errors are not added in quadrature (the window's old cut did, and
read too small for a qz cut and too large for a qy cut; `docs/UNCERTAINTY.md`). It returns a `GISAXSCut` with `.data`, `.recipe`
and `.save(name)`; its items are of kind `gisaxs cut`, and a map's of kind `gisaxs map` (the recipe and `lss_core.gisaxs.summary`
of the map, no grid: `.save(name)` writes the cells, and the recipe remakes them). `gisaxs_frame` returns a `GISAXSFrame`
(`data`, `error`, `geometry`, `labels`, each frame's Monc and absorber). `gisaxs_track` makes the map of each frame alone
and cuts it over the band: `y` the cut's points summed with `sigma` exact (from the cut's covariance), `position` the
intensity-weighted centroid along the cut's axis with `position_sigma` (delta method; NaN where the band's sum is not above 0
or no pixel lies under it, the `notes` say which frames), `t` in seconds by the clock or the counting time (`time='exposure'`),
`sigma_frame` without the background's part and `compare = trends.compare(t, y, sigma_frame)`. `lss_core.live` remakes the
recipes of the map, the cut and the track.
