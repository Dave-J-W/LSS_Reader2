# The pre-reduction chains

Made by `python -m lss_core.chains` from the lists in `lss_core/chains.py` (#938, stage 6 of the pre-reduction refactor #929). Brought up to date before a release (AGENTS.md rule 11), never by hand.

The reader has three kinds of data, and each goes through one pre-reduction before an experiment does its own work (the owner, 2026-12-27: "there's really only three kinds of data: monitors, pilatus, vortex"). Each step below names the function that does it (`module:qualname`), the settings of `PreReduction` (`lss_core/prereduce.py`, the object every reduction takes as `pre=`) that it reads, and what it gives. Each experiment takes its data from one step of a chain, most often the last, and does the rest its own way. A(n) is the absorbers' factor at setting n, 1/T(n); M the divisor; S_ref/S a monitor's gain correction.

These are the chains of `lss_core`, which the Experiment layout's pages and scripts call; the old GUI's own paths are not listed. `tests/test_chains.py` checks the lists against the code: every function named exists, a reduction calls every function of its chain (a cut, Fluorescence and a curve, traced), every setting read is a field of `PreReduction`, and every field is read by some step.

## Pilatus frames (`pilatus`)

The 100K and the 1M. Each frame is read, its pixels checked and given errors, then divided by its divisor, given its gain and its absorbers taken out (`Experiment._frame_normalised`), as the line cuts, GIXOS, GISAXS and the Background frames take it. Reflectivity and GID leave earlier and do the rest their own way.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Upstream in camserver | `lss_core.pilatus3:read_header` | – | the stored frame: camserver corrected each pixel's rate, then applied its flat field (quantised to 1/1024), clamped full counters at Count_cutoff − 1 and set its masked pixels to −2, before writing the file; the header names its tables |
| 2 | Read the frame | `lss_core.images:read_pilatus` | `flat_field` | the frame's counts, cached: for a PILATUS3 frame whose flat field is on file, camserver's flat field applied exactly, FF × round(stored / q) ('exact', the default, #390), or the values as stored ('stored'); every other frame as stored |
| 3 | Bad-pixel pass | `TwoDDetector:TwoDDetector.removeBadPix` | `bad_pixel_iterations`, `bad_pixel_factor` | hot pixels replaced by the mean of their four neighbours: those above (2 + 2i)/i × factor × that mean and above (√(frame mean) + 2)², i the iterations; none at 0 iterations, the default |
| 4 | Pixel errors | `TwoDDetector:TwoDDetector._camserverErrors` | `flat_field` | each pixel's σ from camserver's arithmetic (pilatus3.pixel_uncertainty, conservative: g√n on the counts the counter saw, times the flat field, plus the roundings), √value where it cannot be used (saturated, −2 and bad-pixel-replaced pixels); the saturated pixels flagged as lower bounds (#388) |
| 5 | Pixel quality | `TwoDDetector:TwoDDetector._camserverTiers` | `flat_field` | each pixel's tier (pilatus3.mask_tiers, #391): camserver's −2 and the module edge never summed, the edge ramp kept out of background boxes, a chip boundary warned of |
| 6 | Divisor | `lss_core.experiment:Experiment.frames` | `by` | each frame's record with its divisor as its monitor: the point's Monc, Monp, counting time (Seconds) or 1 ('none') |
| 7 | Monitor error model | `lss_core.divisor:error_model` | `by` | the error model as the divisor needs it: the monitor's own term for Monc and Monp (0.04 % in the budget model, the default), none for the counting time and nothing; the legacy model refuses those two |
| 8 | Gain | `lss_core.experiment:Experiment._scan_gain` | `by`, `gain`, `gain_monp` | the scan's gain factor: S_ref/S of Monc (#M Monc Gain) or of Monp (where its header records it), or Monc's counts per incident photon at the scan's energy ('photons': the gain included, the dark rate subtracted at the scan's median rate); 1 for the counting time and nothing, and where the gain is not known |
| 9 | Absorber factor | `lss_core.absorbers:model_for` | `absorbers`, `absfac`, `calibrated_foils` | the factor per setting, A(n) = 1/T(n): the one given (absfac), 1.0 with the absorbers kept in, else the scan's own model at its energy (#W): the calibrated foils at every Al energy where they are preferred, else 50 µm Al per unit |
| 10 | Normalise the frame | `lss_core.normalise:normalise_frame` | – | R = I × A(n) × gain / M per pixel; σ_R its counting part, σ_I × A(n) × gain / M, in the budget model, and with the monitor's Poisson term I²/M³ in the legacy one |
| 11 | Monitor term | `lss_core.normalise:frame_terms` | – | the frame's MonitorTerms (budget model): every sum over the frame carries Σ R × u_M, u_M the divisor's relative error, added to whole sums rather than pixel by pixel |

- **Upstream in camserver.** Nothing in the reader. pilatus3.read_header reads the header (exposure, Count_cutoff, threshold, flat-field file) that the exact flat field, the pixel errors and the tiers use.
- **Read the frame.** TwoDDetector.openFile reads it with the detector's exact_flat_field, which experiment._pilatus sets from the setting; None follows images.FLAT_FIELD_EXACT, the old GUI's preference.
- **Bad-pixel pass.** TwoDDetector.openFile calls it. Reflectivity's own pass in its boxes (roi_bad_pixel_factor) is apart.
- **Pixel errors.** Only with the exact flat field: the stored one keeps √value everywhere. Cached per file (pilatus3.frame_errors). A detector without a record still has its full counters found (#462).
- **Pixel quality.** None with the stored flat field. The 1M gets tier 0 at its negative pixels (#463). Reflectivity's boxes use the tiers (TwoDDetector.sumROI).
- **Divisor.** divisor.scan_values reads Monp, Seconds or ones. 'photons' divides by Monc; its photons are in the gain.
- **Gain.** experiment.monitor_factor for Monc, divisor.gain for the others (lss_core.monitor.gain_factor, lss_core.flux.photon_factor).
- **Absorber factor.** The one lookup every reduction and the dose take (#934), through Experiment._frame_absfac and absorber_model; prereduce.frame_factors gathers it with the gain and the divisor. A ValueError for absorbers in at an energy whose factor is not known.
- **Normalise the frame.** Through Experiment._frame_normalised (the cut, GIXOS, GISAXS). The Background frames' image (Experiment._background_image, TwoDDetector.sumFiles) does the same arithmetic.
- **Monitor term.** The cut (and so the diffuse track and the burns' GID cuts) and GIXOS carry them.

```mermaid
flowchart TD
    pilatus0["Upstream in camserver<br/>lss_core.pilatus3:read_header"]
    pilatus1["Read the frame<br/>lss_core.images:read_pilatus<br/>reads: flat_field"]
    pilatus2["Bad-pixel pass<br/>TwoDDetector:TwoDDetector.removeBadPix<br/>reads: bad_pixel_iterations, bad_pixel_factor"]
    pilatus3["Pixel errors<br/>TwoDDetector:TwoDDetector._camserverErrors<br/>reads: flat_field"]
    pilatus4["Pixel quality<br/>TwoDDetector:TwoDDetector._camserverTiers<br/>reads: flat_field"]
    pilatus5["Divisor<br/>lss_core.experiment:Experiment.frames<br/>reads: by"]
    pilatus6["Monitor error model<br/>lss_core.divisor:error_model<br/>reads: by"]
    pilatus7["Gain<br/>lss_core.experiment:Experiment._scan_gain<br/>reads: by, gain, gain_monp"]
    pilatus8["Absorber factor<br/>lss_core.absorbers:model_for<br/>reads: absorbers, absfac, calibrated_foils"]
    pilatus9["Normalise the frame<br/>lss_core.normalise:normalise_frame"]
    pilatus10["Monitor term<br/>lss_core.normalise:frame_terms"]
    pilatus0 --> pilatus1
    pilatus1 --> pilatus2
    pilatus2 --> pilatus3
    pilatus3 --> pilatus4
    pilatus4 --> pilatus5
    pilatus5 --> pilatus6
    pilatus6 --> pilatus7
    pilatus7 --> pilatus8
    pilatus8 --> pilatus9
    pilatus9 --> pilatus10
    exp_reflectivity(["Reflectivity<br/>- ROI boxes<br/>- Absorbers out<br/>- Patch<br/>- R and R/R_F"])
    pilatus6 --> exp_reflectivity
    exp_gid(["GID<br/>- Frame scale<br/>- Background in counts<br/>- Per-frame weights<br/>- Pinhole map<br/>- Cuts and rods<br/>- Raw data view"])
    pilatus7 --> exp_gid
    exp_gixos_and_the_diffuse_track(["GIXOS and the diffuse track<br/>- Mean frame of each group<br/>- Qz profile of the band<br/>- Background and neighbours<br/>- Diffuse track"])
    pilatus10 --> exp_gixos_and_the_diffuse_track
    exp_gisaxs(["GISAXS<br/>- Frames summed<br/>- q map<br/>- Cuts<br/>- Track"])
    pilatus9 --> exp_gisaxs
    exp_line_cuts(["Line cuts<br/>- Background subtracted<br/>- Sum All<br/>- Cut<br/>- Peak fits"])
    pilatus10 --> exp_line_cuts
    exp_dynamics_and_burns(["Dynamics and burns<br/>- Burn frames<br/>- Frame readings<br/>- One clock<br/>- Fluorescence burn<br/>- Trends<br/>- Dose"])
    pilatus10 --> exp_dynamics_and_burns
```

Experiments that start here: Reflectivity (after *Monitor error model*); GID (after *Gain*); GIXOS and the diffuse track (at its end); GISAXS (after *Normalise the frame*); Line cuts (at its end); Dynamics and burns (at its end).

## Vortex spectra (`vortex`)

One element or seven. Fluorescence's path: each spectrum read, normalised channel by channel and summed over the window (`Experiment._normalised`). EXAFS leaves after the read and does the rest point by point in its own loop (`lss_core.exafs`), the template for the other Vortex work (the walkthrough's section 2).

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Read the spectra | `lss_core.experiment:Experiment.spectra` | – | one spectrum per point (mcafiles.read_mca, parsed once per file version), the elements in channels summed on the first one's axis (fitcore.fluorescence.combine_channels; a calibration that differs is flagged), with the block's Monc, real and live times, Qz and energy |
| 2 | Divisor | `lss_core.experiment:Experiment._normalised` | `by` | what each spectrum is divided by: its block's Monc (the monitor given), the scan's Monp column (one spectrum to a point), its real time, or 1 |
| 3 | Monitor error model | `lss_core.divisor:error_model` | `by` | as for the frames: the monitor's own term for Monc and Monp, none for the real time and nothing |
| 4 | Absorber factor | `lss_core.absorbers:model_for` | `absorbers`, `absfac`, `calibrated_foils` | A(n) at the scan's #A and energy (#W), as for the frames (fitcore.fluorescence.absorber_factor): one factor per scan |
| 5 | Gain | `lss_core.experiment:monitor_factor` | `by`, `gain`, `gain_monp` | S_ref/S of Monc, or per incident photon at the scan's energy with the dark rate subtracted at the spectrum's own Monc over real time; Monp's S_ref/S where its header records it (divisor.gain) |
| 6 | Real/live | `lss_core.fitcore.fluorescence:real_live` | `dead_time` | each spectrum's dead-time factor, its real over its live time (#@CTIME) |
| 7 | Normalise | `lss_core.fitcore.fluorescence:normalise_spectrum` | – | per channel: counts / divisor × real/live × A(n) × gain; σ √N / M × real/live with the monitor's term (budget model), or Poisson on both (legacy) |
| 8 | Window sum | `lss_core.fitcore.fluorescence:window_sum` | – | Σ over the window (keV, clipped to the spectrum) and its error, the monitor's term taken off each channel and put on the sum (budget model) |

- **Read the spectra.** Upstream, the Xspress3 multiplies its counts by its own dead-time factor before writing (#@DCT, which lss_core.mcaelements reads); the Vortex records its real and live times (#@CTIME).
- **Divisor.** Fluorescence's divide_by None means the monitor as given (Monb, Mond or none), where every other reduction's None means Monc.
- **Absorber factor.** The one lookup (#934), through Experiment._frame_absfac; EXAFS takes it at each point's energy.
- **Gain.** Scans whose gain is not known get no factor and are listed in the result's unknown_gain.
- **Real/live.** The one copy (#934) Fluorescence and EXAFS take. dead_time has one value, 'real/live'; the code does not consult the setting yet (the dead-time models of #612 would).
- **Normalise.** Without a divisor (monitor None) the spectrum stays raw counts.

```mermaid
flowchart TD
    vortex0["Read the spectra<br/>lss_core.experiment:Experiment.spectra"]
    vortex1["Divisor<br/>lss_core.experiment:Experiment._normalised<br/>reads: by"]
    vortex2["Monitor error model<br/>lss_core.divisor:error_model<br/>reads: by"]
    vortex3["Absorber factor<br/>lss_core.absorbers:model_for<br/>reads: absorbers, absfac, calibrated_foils"]
    vortex4["Gain<br/>lss_core.experiment:monitor_factor<br/>reads: by, gain, gain_monp"]
    vortex5["Real/live<br/>lss_core.fitcore.fluorescence:real_live<br/>reads: dead_time"]
    vortex6["Normalise<br/>lss_core.fitcore.fluorescence:normalise_spectrum"]
    vortex7["Window sum<br/>lss_core.fitcore.fluorescence:window_sum"]
    vortex0 --> vortex1
    vortex1 --> vortex2
    vortex2 --> vortex3
    vortex3 --> vortex4
    vortex4 --> vortex5
    vortex5 --> vortex6
    vortex6 --> vortex7
    exp_fluorescence_xfntr(["Fluorescence (XFNTR)<br/>- Monitor rule<br/>- Fit lines<br/>- Per-element fits<br/>- Repeats merged"])
    vortex7 --> exp_fluorescence_xfntr
    exp_exafs(["EXAFS<br/>- Beam off or slow<br/>- Absorbers at the point<br/>- μ at the point<br/>- Monitor rule<br/>- Scans merged<br/>- Athena/Larch file"])
    vortex0 --> exp_exafs
    exp_dynamics_and_burns(["Dynamics and burns<br/>- Burn frames<br/>- Frame readings<br/>- One clock<br/>- Fluorescence burn<br/>- Trends<br/>- Dose"])
    vortex7 --> exp_dynamics_and_burns
```

Experiments that start here: Fluorescence (XFNTR) (at its end); EXAFS (after *Read the spectra*); Dynamics and burns (at its end).

## SPEC columns (`columns`)

The monitors, counters and clocks of a SPEC scan, as Alignment's curves take them (`Experiment.curve`). A monitor is a divisor and a witness, never corrected for the absorbers; a counter is divided, given its gain and its absorbers taken out; Seconds is a divisor and a time axis, Epoch a time axis only.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Read the SPEC file | `spec_routines:specread` | – | every scan's columns (a column is kept only where every row has a value) and header: #A (the absorbers), #W (the energy), the #M gain lines |
| 2 | Divisor | `lss_core.experiment:Experiment.curve` | `by` | a column over Monc (photons too), Monp, the counting time (Seconds) or nothing, never over itself; σ Poisson on both, √y / M over the counting time, which carries no error of its own |
| 3 | Gain | `lss_core.experiment:monitor_factor` | `by`, `gain`, `gain_monp` | S_ref/S of Monc, or per incident photon at the scan's energy with the dark rate subtracted at the scan's median rate; Monp's S_ref/S where its header records it (divisor.gain) |
| 4 | Columns the absorbers reach | `lss_core.experiment:_monitor_like` | – | which columns are a detector's reading: the monitors (Mon…), Seconds, Epoch and time never pass the absorbers (Monc and Monp sit upstream of them) |
| 5 | Absorbers out | `lss_core.experiment:Experiment.absorber_model` | `absorbers`, `calibrated_foils` | a detector's column × A(n) at each point's setting (the scan's Absorber column, else its #A), from the scan's own model at its energy; where that is not known the column stays as recorded and its name says so |

- **Read the SPEC file.** Read once per file version by Experiment; Scan.columns and Scan.parameters hold it.
- **Divisor.** PreReduction.curve_kw names the column for Alignment's curves; the timeline's height fits divide by divisor.scan_values.
- **Absorbers out.** absfac is not read here: Experiment.curve takes the scan's own model whatever factor is given.

```mermaid
flowchart TD
    columns0["Read the SPEC file<br/>spec_routines:specread"]
    columns1["Divisor<br/>lss_core.experiment:Experiment.curve<br/>reads: by"]
    columns2["Gain<br/>lss_core.experiment:monitor_factor<br/>reads: by, gain, gain_monp"]
    columns3["Columns the absorbers reach<br/>lss_core.experiment:_monitor_like"]
    columns4["Absorbers out<br/>lss_core.experiment:Experiment.absorber_model<br/>reads: absorbers, calibrated_foils"]
    columns0 --> columns1
    columns1 --> columns2
    columns2 --> columns3
    columns3 --> columns4
    exp_alignment(["Alignment<br/>- Scan-shape fits<br/>- Beam height<br/>- Beam width<br/>- g_l2 and g_l3<br/>- Absorber ratio"])
    columns4 --> exp_alignment
    exp_the_timeline(["The timeline<br/>- Spans and steps<br/>- Height-scan fits<br/>- Dose by spot"])
    columns1 --> exp_the_timeline
```

Experiments that start here: Alignment (at its end); The timeline (after *Divisor*).

## The experiments

Each experiment after the pre-reduction (the walkthrough's section 4, `docs/notes/2026-12-27-pre-reduction-walkthrough.md`): where it takes its data from, then its own main steps.

### Reflectivity

Takes **Pilatus frames** after *Monitor error model*, and does the rest its own way.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | ROI boxes | `lss_core.reflectivity:frame_row` | – | one point per frame: the signal box less the background boxes, over the frame's divisor (the spot found frame by frame on the 1M; the tiers kept out as their roles say; a box holding a full counter flagged, and left out of the patch by default, saturated='exclude') |
| 2 | Absorbers out | `lss_core.experiment:Experiment._absorber_factors` | `absorbers`, `calibrated_foils` | each scan's rows × A(n) from its #A at its energy (Experiment.absorber_model), the foils' prior moved into those units; a factor not known: kept in, and said. R and R/R_F are the same either way (I57) |
| 3 | Patch | `lss_core.reflectivity:patch` | – | the scans joined: the joint fit (the default) with the foils' prior and the between-scan steps, or the legacy patch; repeats merged first (reflectivity.merge_identical) |
| 4 | R and R/R_F | `lss_core.reflectivity:finish` | – | R normalised to 1 below Qc (and by a typed norm_factor), Qoff, R/R_F |

- **Absorbers out.** absfac is not read here: a factor given does not reach Reflectivity.

The gain and per photon do not apply: the patch takes each scan's level out.

### GID

Takes **Pilatus frames** after *Gain*, and does the rest its own way.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Frame scale | `lss_core.gid:frame_scale` | `by`, `absorbers`, `absfac`, `calibrated_foils` | what each frame over its divisor is multiplied by: its gain ('monitor'), × A(n) ('absorbers'), or × A(n) × Monc's counts per incident photon ('photons', the dark rate not subtracted) |
| 2 | Background in counts | `lss_core.pinhole:frame_counts` | – | N − kB on the pixels counted, variance N + k²σ_B²: B the Background frames' image made by the whole chain (Experiment._background_image), k = factor × M / (A(n) × gain) (normalise.counts_per_unit) |
| 3 | Per-frame weights | `lss_core.pinhole:frame_weights` | – | W = M / scale × the footprint fraction at the column's 2θ × the polarisation P(2θ, β), per pixel: the only place the normalisation enters the map |
| 4 | Pinhole map | `lss_core.gid:pinhole_patch` | – | each Qz level mapped, each column at its own 2θ with the response mode, frames merged into bins as a ratio of sums (Σ counts / Σ W); the levels joined at the set's calibrated S4–detector distance |
| 5 | Cuts and rods | `lss_core.experiment:GIDResult.cut` | – | a band of the map summed along Qxy or Qz, with the join part shared by a level (gid.cut_map) |
| 6 | Raw data view | `lss_core.experiment:Experiment.gid_view_image` | `absorbers`, `absfac`, `calibrated_foils` | one frame over its divisor with the absorbers out (A(n), no gain), on its pixels' 2θ and β |

- **Frame scale.** Its absorber factor is the one lookup (absorbers.model_for, #934), the calibrated foils as the preference says (GIDParams.calibrated_foils). PreReduction.gid_params turns the settings into GIDParams' normalise, gain, absfac and calibrated_foils.
- **Background in counts.** The legacy patch does the same in gid.net_frame.

The gain is GIDParams.gain's (Experiment._scan_gain); the absorbers and per photon are the frame scale's.

### GIXOS and the diffuse track

Takes the end of **Pilatus frames**.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Mean frame of each group | `lss_core.gioxs:mean_frame` | – | the normalised frames in groups of aveframe (all in one by default), each group's mean (Σ / n, √Σσ² / n) |
| 2 | Qz profile of the band | `lss_core.gioxs:profile` | – | the mean frame summed over the band's columns (the direct beam's ± 4 by default) against Qz, every group at the first frame's geometry |
| 3 | Background and neighbours | `lss_core.gioxs:subtract_and_average` | – | the Background frames' profile (their image from the whole chain, in the same columns at the sample's geometry) subtracted row by row, then avepoint neighbours averaged, the errors exact (#448) |
| 4 | Diffuse track | `lss_core.experiment:Experiment.diffuse_track` | – | per frame, a cut over the band with the background subtracted and its points summed (gioxs.cut_total: a frame's monitor amplitudes linearly, then in quadrature), against the clock or the exposure; trends.compare of the frames |

GIXOS reduces the frames as Experiment._gioxs_frames normalises them (gioxs.reduce); the track goes through Experiment.cut.

### GISAXS

Takes **Pilatus frames** after *Normalise the frame*, and does the rest its own way.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Frames summed | `lss_core.cuts:sum_frames` | – | several frames as the window's Sum All: their counts and divisors summed and normalised once, Σ N / Σ M |
| 2 | q map | `lss_core.gisaxs:qmap` | – | the frame regridded linearly onto a (Qxy, Qz) grid at the first frame's geometry, with the regridding's weights |
| 3 | Cuts | `lss_core.gisaxs:cut` | – | every bin of a band summed, both ends included, the error exact through the regridding's weights |
| 4 | Track | `lss_core.experiment:Experiment.gisaxs_track` | – | a band's intensity and position frame by frame against time |

The raw-counts mode (a preference) takes the frames as read, before the divisor, their mean when several. The Background frames' image is taken from each normalised frame first (normalise.subtract_background).

### Line cuts

Takes the end of **Pilatus frames**.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Background subtracted | `lss_core.normalise:subtract_background` | – | each normalised frame − factor × B, B the Background frames' image made by the whole chain; variance σ² + factor² σ_B², B's monitor terms added at −factor; negative pixels set to 0 with ignore negative |
| 2 | Sum All | `lss_core.cuts:sum_frames` | – | the frames summed as a ratio of sums, Σ N / Σ M (the owner's F91, the default), or the old GUI's mean of the normalised frames (cuts.mean_frame); with reject, the pixels Poisson cannot explain from the other frames left out first (stack.find) |
| 3 | Cut | `lss_core.cuts:frame_cut` | – | a direction ('Q H', 'Q V', 'Pix H', 'Pix V') and a range, on pixels, angles, Q or a diffuse axis |
| 4 | Peak fits | `lss_core.experiment:CutResult.fit` | – | the peaks of every cut (fitcore.peaks.fit_all), as the window's Fit peaks |

### Fluorescence (XFNTR)

Takes the end of **Vortex spectra**.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Monitor rule | `lss_core.experiment:Experiment._fluorescence_doubt` | – | with the rule on (level 1 or more), the points where Monc, Monp and the elastic disagree left out (monitordoubt), and said |
| 2 | Fit lines | `lss_core.experiment:FluorescenceResult.fit_lines` | – | the line fitted in each spectrum: escapes, pile-up, the live-channel guard |
| 3 | Per-element fits | `lss_core.experiment:FluorescenceResult.fit_elements` | – | each element of a multi-element file fitted on its own |
| 4 | Repeats merged | `lss_core.experiment:FluorescenceResult.merge` | – | rows within a window in Qz merged (fitcore.fluorescence.merge_rows), the Qz jitter added to the errors |

Beam-off and slow points leave only with the monitor rule on, and an empty window gives 0 with error 0 (the walkthrough's section 2; decisions 1 and 2 of its section 6 would follow EXAFS).

### EXAFS

Takes **Vortex spectra** after *Read the spectra*, and does the rest its own way.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Beam off or slow | `lss_core.exafs:_too_slow` | – | a point whose monitor counted nothing, or below 2000 counts per second of real time (min_monitor_cps), left out and counted in the notes |
| 2 | Absorbers at the point | `lss_core.exafs:_absorber` | `absorbers`, `absfac`, `calibrated_foils` | A(n) at the point's own #Energy ('point', the default) or at the scan's #W ('scan'): the calibrated foils or 50 µm Al per unit, or the factor given |
| 3 | μ at the point | `lss_core.exafs:exafs` | `by`, `gain`, `gain_monp`, `dead_time` | IF = the window's raw counts (fitcore.fluorescence.window_sum on the spectrum's energy axis) × real/live × A(n); I0 = the block's Monc over its gain, or per incident photon at the point's own energy (exafs._photon_g, the dark rate not subtracted), Monp from the scan's column, the real time, or 1; μ = IF / I0, its counting error from at least one count |
| 4 | Monitor rule | `lss_core.exafs:ExafsResult.recut` | – | its own judge: the elastic witness, a step at a Monc drop, a drift on each side of the edge; levels 0–3; cut again without reading again |
| 5 | Scans merged | `lss_core.exafs:ExafsResult.merge` | – | the rows of every scan within a tolerance in energy added, Σ IF / Σ I0 |
| 6 | Athena/Larch file | `lss_core.exafs:ExafsResult.save` | – | a column file Athena and Larch read, with its provenance header |

- **μ at the point.** real/live is applied always here too; the setting is not consulted. exafs._pre_keywords turns a PreReduction into the loop's keywords; exafs.fitted fits each point's line instead (Fit lines).

Its own per-point loop is the pre-reduction of EXAFS: it does not use the chain's later steps.

### Alignment

Takes the end of **SPEC columns**.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Scan-shape fits | `lss_core.fitcore.peaks:fit_scan` | – | a peak, an edge or a box fitted to the curve; a sample-height scan with the height-scan options |
| 2 | Beam height | `lss_core.experiment:Experiment.beam_height` | – | 1.0645 × the median rising-edge FWHM of the sample-height scans (dose.height_scan_data: the Pilatus counter over Monc, or over the monitor the page gives; dose.rising_edge) |
| 3 | Beam width | `lss_core.experiment:Experiment.beam_width` | – | from the S1 slit scans' profiles (dose.slit_profile), the counter as recorded: a monitor downstream of S1 would divide the profile out |
| 4 | g_l2 and g_l3 | `lss_core.alignment:fit_g_l2` | – | the height scans' centres against the incidence angle, offset − length × sin α, for g_l2 (and g_l2 − g_l3, alignment.fit_g_l3) |
| 5 | Absorber ratio | `lss_core.alignment:fit_absorber_ratio` | – | an absorber scan's ratio, source rate and dead time, from its counts over Monc and Seconds |

### Dynamics and burns

Takes the end of **Pilatus frames** and **Vortex spectra**.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Burn frames | `lss_core.experiment:Experiment.burn` | – | a burn's frames: in reflectivity geometry Reflectivity's boxes (Experiment.reflectivity), in GID geometry each frame's line cut ('Pix H' over the mean frame's signal rows, burn.signal_rows) |
| 2 | Frame readings | `lss_core.burn:measure_gid` | – | each frame's profile read by the template, the moments or a fit |
| 3 | One clock | `lss_core.dynamics:run` | – | a run's GID frames' cuts and MCA spectra (Fluorescence's, Fit lines) on one time axis (dynamics.gid_times, dynamics.mca_times), its peaks followed (dynamics.follow_peaks) |
| 4 | Fluorescence burn | `lss_core.experiment:Experiment.burn_fluorescence` | – | an MCA series' line, fitted in each spectrum on Dynamics' clock, made a burn (burn.from_line) |
| 5 | Trends | `lss_core.burn:analyse` | – | each quantity's trend against time or dose, with its threshold and confidence |
| 6 | Dose | `lss_core.dose:scan_dose` | – | photons (or Monc counts) through the absorbers per point, per mm² with the beam's size |

- **Dose.** Its absorbers (dose.absorber_factor) take the calibrated foils whatever calibrated_foils says (decision 4 of the walkthrough's section 6).

A burn in reflectivity geometry takes the frames as Reflectivity does, after the monitor error model.

### The timeline

Takes **SPEC columns** after *Divisor*, and does the rest its own way.

| # | Step | Function | Settings read | Gives |
|---|---|---|---|---|
| 1 | Spans and steps | `lss_core.timeline:build` | – | each scan's span on one clock, the motor steps and the dated comments |
| 2 | Height-scan fits | `lss_core.fitcore.peaks:fit_super_gaussian` | – | each sample-height scan's Pilatus counter over the divisor (divisor.scan_values) fitted by a super-Gaussian |
| 3 | Dose by spot | `lss_core.timeline:dose_track` | – | the dose of every scan with a position (Experiment.dose), by spot, and its fraction of the nearest burn test's dose |

## Where each setting acts

Every field of `PreReduction`, its default and the steps that read it.

| Setting | Default | Read by |
|---|---|---|
| `by` | `'Monc'` | Pilatus frames: Divisor, Monitor error model, Gain; Vortex spectra: Divisor, Monitor error model, Gain; SPEC columns: Divisor, Gain; GID: Frame scale; EXAFS: μ at the point |
| `gain` | `True` | Pilatus frames: Gain; Vortex spectra: Gain; SPEC columns: Gain; EXAFS: μ at the point |
| `gain_monp` | `True` | Pilatus frames: Gain; Vortex spectra: Gain; SPEC columns: Gain; EXAFS: μ at the point |
| `absorbers` | `True` | Pilatus frames: Absorber factor; Vortex spectra: Absorber factor; SPEC columns: Absorbers out; Reflectivity: Absorbers out; GID: Frame scale, Raw data view; EXAFS: Absorbers at the point |
| `absfac` | `None` | Pilatus frames: Absorber factor; Vortex spectra: Absorber factor; GID: Frame scale, Raw data view; EXAFS: Absorbers at the point |
| `calibrated_foils` | `True` | Pilatus frames: Absorber factor; Vortex spectra: Absorber factor; SPEC columns: Absorbers out; Reflectivity: Absorbers out; GID: Frame scale, Raw data view; EXAFS: Absorbers at the point |
| `flat_field` | `None` | Pilatus frames: Read the frame, Pixel errors, Pixel quality |
| `bad_pixel_iterations` | `0` | Pilatus frames: Bad-pixel pass |
| `bad_pixel_factor` | `1` | Pilatus frames: Bad-pixel pass |
| `dead_time` | `'real/live'` | Vortex spectra: Real/live; EXAFS: μ at the point |

## How this page is made

The lists are `CHAINS` and `EXPERIMENTS` in `lss_core/chains.py`. `python -m lss_core.chains > docs/chains.md` writes this page; the Tools item "The pre-reduction chains" runs the same (`lss_toolbox/catalog.py`, id `chains`). A function renamed or moved, or a setting added, fails `tests/test_chains.py` until the lists say so. The page is refreshed before a release, and `pytest -m release` checks that it is current.
