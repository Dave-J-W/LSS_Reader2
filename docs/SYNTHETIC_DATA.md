# Synthetic data: catalogue, how to use it, what is missing

Written 2026-11-22 (owner: "Spearhead a synthetic data revolution. Catalog
all the synthetic data generation we have, the unmet needs, and then fill
the gaps. Reflectivity synthetic data should be first made in the reduced
form, rather than images. Kiessig fringes and the response of water-air
interface are critical components of the synthesis. Keep notes for other
agents to use the generators for testing.").

Two places hold generators:

- `tests/synth.py`: the original writers (SPEC text, Pilatus TIFF, MCA)
  and the small data sets the GUI tests and fixtures use. **Its outputs
  must not change**: the legacy export fixtures, the crash baselines and
  many tests depend on them byte for byte. Add new generators elsewhere.
- `tests/synthetic/` (new, a package; import as `from synthetic import
  xrr` from any test, since `tests/` is on `sys.path`): generators with
  known truth, GUI-free, each with its own tests (`tests/test_synthetic_*.py`).

Throughout, "measured" means a number computed here by running the code;
"read" means taken from a document or code without running it; values
"from memory" are literature values not checked against the source in this
session (the NIST site could not be reached).

## 1. Quick start

### A whole synthetic beamtime (2026-12-03, #398)

One call writes a folder like a real beamtime's: several SPEC files, one per kind of experiment, sharing one
`pilatus/` (and `vortex/`, `pilatus1m/`), every file named by its SPEC file, with the truth beside each data set
and a manifest of the `Experiment` calls that reduce them. From Python (`tests/` on `sys.path`, as in the suite):

```python
from synthetic import beamtime
m = beamtime.make_beamtime(tmp_path, 'small', seed=0)     # a test: write under tmp_path, ~6 s, ~5 MB compressed
m = beamtime.cached('medium')                              # a benchmark: built once, reused ($LSS_SYNTHETIC_CACHE)
for d in m.datasets:                                       # name, kind, spec, scans, call, truth, frames, spectra, bytes
    print(d.name, d.call)                                  # e.g. exp.gid([1, 2, 3, 4, 5, 6])
res = m.run('gid')                                         # the call on a fresh Experiment (or m.run(d, exp))
m.experiment('xrr_film')                                   # an Experiment of one SPEC file
```

From a shell (the Tools window's "Open a synthetic data set" runs the same; its last line is `SPEC <path>`, the first
reflectivity file):

    python tests/tools/synthetic_dataset.py --out DIR --kind beamtime --size small    # or medium, large

What is in it (written on this machine, 2 of 4 CPUs shared, 2026-12-03; frames deflate-compressed for `small` and
`large`, uncompressed as the detector writes them for `medium`; the table is `beamtime.SIZES`, and a caller can pass
a `beamtime.Size` of its own):

| data set (SPEC file) | what | small | medium | large |
|---|---|---|---|---|
| `xrr_water`, `xrr_dppc`, `xrr_film` | reflectivity of three samples (the film 200 Å, Kiessig fringes), scans joined by absorbers | 2 scans, 29 frames each | 3 scans, 42 each | 5 scans, 59 each |
| `gid` | GID pinhole sets, Qz levels × scans × frames | 2 × 1 × 15 | 3 × 2 × 17 | 7 × 3 × 41 |
| `xfntr` | fluorescence near total reflection, one MCA file per Qz | 8 spectra | 24 | 60 |
| `mca` | an MCA series, a Zn line decaying on the 12 keV beam's scatter | 8 | 60 | 400 |
| `burn_xrr`, `burn_gid` | one-spot burns, decay time 400 s, Poisson | 11 frames each | 50 each | 400 each |
| `sh` | sample-height scans (`a2scan sh oh`), beam height 0.0326 mm | 3 × 11 frames | 4 × 21 | 20 × 21 |
| `dynamics` | interleaved GID / MCA run (`interleaved`, preset `ordering`) | 21 scans, 38 frames, 10 spectra | 33, 90, 25 | 69, 278, 99 |
| `p1m` | Pilatus 1M reflectivity (`pilatus1m`) | 1 kind, 3 frames | 3 kinds, 27 | 3 kinds, 27 |
| `escan` | an energy scan across an edge (`escan`, per-point MCA file) | 1 × 12 points | 2 × 60 | 4 × 150 |
| **total** | | **213 frames, 38 spectra, 5 MB, 6 s** | **529, 229, 302 MB, 16 s** | **2563, 1159, 90 MB, 125 s** |

`seed` fixes every draw (the same seed gives identical files; `tests/test_synthetic_beamtime.py` hashes them). The
manifest (`beamtime.json`, relative paths) holds each data set's calls: `exp.reflectivity([...])`,
`exp.gid([...])`, `exp.fluorescence([...], window=(...), absfac=1.4247)`, `exp.burn(1)`, `exp.beam_height([...])`,
`dynamics.run(exp, list(exp.scans))`, `exafs.exafs(exp, [...], window=(...))`. The truth files (`truth/<name>.json`,
`.csv` for a curve) hold what each set was drawn from. `gid_pinhole` alone: `gid_pinhole.make_set(root, levels=3,
scans_per_level=2, points=21, seed=1)`.

### The first generators

```python
from synthetic import xrr, xrr_scans as xs, xrr_images as xi

profile = xrr.dppc()                                   # or bare_water(), film(100.0)
data = xs.measure(profile, xs.nx_like_plan(), seed=3)  # reduced scans, Poisson noise
data.per_scan[1]          # (N, 7) Qz, net, σ, S, σ_S, B1, B2 per Monc: as ReflectivityResult.per_scan
data.true_join_factors()  # {join: factor} the legacy chain should find
data.nominal_join_factors()   # {join: (factor, rel. error)}: the foils' known ratios
data.truth(qz)            # R(Qz) the scans were drawn from

from lss_core import reflectivity as refl
joined = refl.patch(data.per_scan, data.order)         # the reader's legacy chain
spec = xi.render(data, tmp_path, 'xrr')                # SPEC + pilatus/ frames: the whole GUI path
```

`measure(..., expected=True)` gives the expectations (no noise) for exact
checks; `seed` may be a `numpy.random.Generator` for Monte Carlo loops
(1.3 ms per NX-like data set, measured).

## 2. Catalogue

### 2.1 New (`tests/synthetic/`)

| Module | Makes | Physics | Tests |
|---|---|---|---|
| `xrr` | R(Qz), R/R_F, ρ(z) of layered liquid interfaces | Fresnel with absorption; Parratt recursion (dynamical); Névot–Croce or Debye–Waller roughness per interface; capillary-wave σ; kinematic master formula; Gaussian Qz resolution; presets bare water, DPPC, film | `test_synthetic_xrr.py` |
| `xrr_scans` | Reduced reflectivity scans as measured, with truth | counts = R·flux·t·slits/attenuation; calibrated foils; Monc/Monp; flat background through the foils; the reader's ROI boxes; Poisson; faults (P29 monitor, foil off) | `test_synthetic_xrr_scans.py` |
| `xrr_images` | SPEC file + Pilatus TIFFs from those scans | box sums reproduce the reduced rows exactly | `test_synthetic_xrr_images.py` |
| `gid_levels` | Legacy GID frames (in memory) with 1–3+ Qz levels and known map T(2θ, β) | the legacy patch's geometry, area and polarisation corrections put in so the patch can divide them out | `test_synthetic_gid_levels.py` (P36, P37 strict xfails) |
| `burn_pairs` (2026-11-25, F76) | Burns of one sample at several fluxes with rate ∝ flux^β (β = 1 dose, 0 time; a mixture; none; rises), strip-to-strip scatter of the rate, Gaussian noise; as `reciprocity.Burn`s | y = exp(−λ₁ φ^β t), λ₁ from the fall at the lowest flux; the law of change is an assumption (first-order kinetics) | `test_reciprocity.py` |
| `burn_profiles` | GID burn profiles over time with a stated change | fade, broaden at constant area, shift, fade under a shoulder, rising floor, none; the shoulder's shape (Gaussian, Lorentzian, lopsided, two-component, none) and its own change, and a fade on top of any change (P44, 2026-11-27); Poisson on counts | `test_synthetic_burn_profiles.py` |
| `xfntr` | XFNTR yield curves, MCA spectra and files | \|T\|², penetration depth 1/Im Q_s, surface + bulk ions, escape absorption, footprint seen; Si-detector resolution FWHM(E); Kα/Kβ, elastic, background | `test_synthetic_xfntr.py` |
| `mca` (2026-11-23, F90; **paused 2026-11-24, awaiting real data**) | MCA spectra of fluorescence lines with the beam's scatter under them, every part kept apart per channel, with known truth; MCA files for the reader (`write_dataset`) | Kα1/Kα2/Kβ1 at X-ray Data Booklet energies (Fe, Ni, Cu, Zn, Ga, Br), excited above their K edges; Rayleigh; Compton at E0/(1+(E0/mc²)(1−cos 2θ)) with a hydrogenic Doppler profile (valence) and an O 1s core wing cut off at E0 − 0.532 keV (impulse approximation); Si-detector photopeak (Fano), exponential tail and shelf (Hypermet), Si K escape peaks at E − 1.740 keV (Reed's fraction, 0.10 % at 10 keV); background; calibration offset and gain error; Poisson | `test_synthetic_mca.py` |
| `mca_more` (2026-11-25, XRF shootout) | `mca`'s spectra for any element and line family in `data/xrf_tables.json` (K lines Ca to Y; L lines of La, Nd, Sm, Eu, Gd, Tb, Dy, Er, Lu, Pb, tabulated also just above each L edge and across L2 to L1 since #548) and water's Compton scatter from tabulated Hartree–Fock profiles | line energies and intensities at the beam energy from xraylib (`CS_FluorLine_Kissel_Cascade`); Biggs, Mendelsohn and Mann (1975) profiles of O 1s, 2s, 2p and H 1s in the impulse approximation (`compton='biggs'`); `mca`'s detector response unchanged; tables made by `tests/tools/xrf_tables.py` | `test_mca_more.py` |
| `mca_widths` (2026-12-04, #419; `tests/synthetic/mca_widths.py`) | 4096-channel spectra like a real high-count sum (1e7 to 1e9 counts) on channels of unequal width: a period-4 width pattern (+2, −1, −2, +1 %) whose size drifts linearly by ±30 % along the spectrum, plus a random width error of 0.3 % per channel; the pattern-free **twin** (same photons, same random widths) for false alarms; truth = the widths, and the class amplitudes a counts-weighted fit finds over any channel weights (`truth.amplitude`) | every part integrated over the channels' true edges with `mca._response`: five K families (`mca_more`) and 32 weak and medium single lines, all at the detector's width (sigma 16 to 25 channels; Si, Fano, 0.09 keV noise); 5–25 % exponential tails, 0.2–1 % shelves, Si escape peaks; Rayleigh and water's Compton hump from Biggs profiles with the O 1s edge; a falling continuum behind a 0.35 keV threshold; calibration offset ±0.03 keV and gain ±0.5 % per seed; Poisson draws. Assumptions: all strengths invented; the 0.3 % random scatter was chosen so that the #408 check fails as it did on the real spectrum, not measured | `test_synthetic_mca_widths.py`; the check on it: `test_mca_widths.py`, `python -m fitstudies.mca_width_study` |
| `xrf_blanks.BlankCond` (2026-11-25, XRF shootout on real scatter; `fitstudies/xrf_blanks.py`) | a **real** scatter-only blank (`tests/reference/mca_scatter/`, the 10 with no line in their region) thinned by a binomial draw to a chosen number of counts in a line's box, plus a `mca_more` line family of known photons drawn with the detector measured on that blank | everything under the line is measured: Compton profile, tails, the Si escape peak of the scatter; the line's width, tail, shelf and escape from `docs/studies/mca_scatter/scatter_fits.csv` (no high-energy tail); thinnings of one blank share a fraction p of their counts (p <= 0.23 in the study) | `test_xrf_blanks.py` |
| `xrf_models.write_twin` (2026-11-25, models study; `fitstudies/xrf_models.py scatter`) | a **model twin** of each clean public blank: one Poisson draw on the blank's channels of the elastic, Compton and background parts of a scatter model fitted to it (`generator`, `gaussian` or `full`), written as a blank file for `xrf_blanks.py --blank-dir`; `--redraw` gives a second, independent draw (the floor) | the full model is within about 1 % of the real blank in the boxes under a line (readout B at 6.1 keV, 2 keV below the beam: up to 11 %); the nuisance lines the fit finds in the real blanks (a Cu-shaped feature worth 1-11 % of a Cu box) are left out, so a twin is cleaner than its blank; one draw each | `test_xrf_models.py` |
| `xrf_blanks.LINE_SHAPES` (2026-11-25, models study; `xrf_blanks.py --line-shape`) | the injected lines' tail and shelf: `elastic` (the detector measured on the blank's elastic line, the C66 default), `gaussian` (none), or `line`, the medians measured on real lines (readout A 3.4 % over 56 eV with a 12.6 % shelf; readout B 45.8 % over 58 eV) | readout B's real lines carry 23-81 % in a short tail depending on the element (median 46 %), so `line` is the median element; readout A's shelf may be partly background (`docs/studies/xrf_models/README.md` 2b); the width stays each blank's | `test_xrf_models.py` |
| `dynamics` (2026-11-28, F115) | An interleaved run on disk: GID scans (frames at Det_Th 16.2°) and `getandsave_mca` scans in turn, old time format (`#D` per scan, Epoch), per-point MCA files with `#D` per block (`make_run`) | the GID rod's amplitude, column and σ follow 1 − exp(−t/300 s), the line's counts exp(−t/600 s); the MCA headers carry only `#S #D #V`, as the real ones; the spectra are live-time 0.9 of real; Poisson with `seed` | `test_dynamics.py` |
| `growing` | A finished data set replayed into another folder line by line, images late | SPEC writes line by line; images lag; MCA files with their scan | `test_synthetic_growing.py` |
| `interleaved` (2026-11-28, F115, #206; GID guy) | An **interleaved GID / MCA run** on disk, with known kinetics, for the Dynamics tab (fuller than `dynamics`, the core's one-rod run): a GID-only phase (Det_Th maps, GID steps), then cycles of alignment (`a2scan sh oh`, Det_Th 0), MCA step (`ascan ih` at zero range, per-point MCA file `vortex/<spec>_<scan>_mca`) and GID step (`ascan ih` at zero range, frames at fixed Det_Th), with map + XFNTR (`hklscan` with `#V`) blocks every few cycles and at the end. Presets `ordering`, `two_phase` and `melting` differ in their dynamics, elements (Br/Zn, Fe/Cu, Ga/Ni) and GID peaks (one or two). `Protocol` sets the sizes and times, and `time_unit` stretches the kinetics. `truth.gid` and `truth.mca` give one row per frame or spectrum | The file layout follows real 15-ID-C files: `#P` names with values on the next `#` line, `#W #M #A #B0 #B1 #V`, `Epoch` (seconds since `#E`) and `Seconds`, the last `#L` column the scan's own detector, H = the in-plane Q of Det_Th, and the per-point MCA blocks of `mca_save_point` with `#@CHANN #@CALIB #Energy`. `drop_spectra` gives files with fewer blocks than points, as real files can be; `mca_date` writes each block's `#D` at the end of counting (the core's assumption) or at its start (#207's open question). Everything else is invented and copies no measurement. Peaks are Gaussians in the cut's 4π sin θ/λ on `synth.gid_burn_image`'s rod; spectra are `mca.spectrum`'s; Poisson with `seed` | `test_synthetic_interleaved.py` (also `lss_core.dynamics` on it: every frame and spectrum, one track per peak, times on the truth's) |
| `pilatus1m` (2026-12-01, #338; Reflection guy) | A SPEC file with Pilatus 1M reflectivity scans and their TIFF frames in `pilatus1m/` (`#B0`, `#B5 x y D 0`, `#W`), one scan per kind: `moving` (a still detector, the spot D tan 2α / p from the beam), `following` (the 1M stage follows: the spot 3.5 px from the beam, the first frame optionally still out), `reversed` (the pre-2019 series: the other way, 450 px per Å⁻¹, 47 px per Å⁻¹ sideways). `truth` gives each frame's spot (file and reader pixels), expected counts and whether the stage tracked; `noise=False` writes the expected counts | One spot (2-D Gaussian) with a streak on the beam's side, a flat background, Poisson; the 1M's module gaps at -1 and 200 seeded bad pixels at -2. Widths, streak share, background and the spot-over-background range are calibrated on real 1M frames (`CALIBRATION`: parameters only, no pixels); the counts' fall with Qz is an effective power law, not physics. The SPEC file cannot tell the kinds apart, as on real files | `test_synthetic_pilatus1m.py` (two strict xfails: the #238 box on the following and reversed kinds) |
| `gid_pinhole` (2026-12-03, #398) | **GID data on disk with several Qz levels**: a SPEC file of `ascan dth` scans (NX school scans 11/12's header layout, `#G0`, `#P0..#P9`, 17 columns) and Pilatus 100K frames in `pilatus/`, 1-19 Qz levels (`levels=n` raises the arm 3.5° a level, or a list of Qz), one or more scans per level (overlapping Det_Th ranges), per-level and per-scan scales (what the reader's joins fit), optional column response, a beam's light along its axis (`beam`, `NX_BEAM`: NX 11's beam, which no column response follows; #483) and a header S4-detector distance other than the one the frames are drawn at (`header_dp`, to test a calibration; #483), Poisson with `seed` or float32 expected counts | counts = M · s_unit · A(2θ_c) · P(2θ, β) · R(c) · L(x) · lit(c) · T(2θ, β) (L the beam's light at the point x on the beam axis the column sees, 1 without `beam`), the reader's own weights and exact pixel angles (`lss_core.pinhole`), T two Bragg rods (Gaussian in 2θ, falling with Qz) on smooth diffuse scatter (invented). A flat truth comes back from `Experiment.gid` to 1e-6; with rods the map is the truth binned as the reader bins it (`GIDTruth.binned_map`) to 1 % in 90 % of the cells; level and scan factors within 3 σ (4 % with rods). Frame files are deflate-compressed unless `compress=False` (pixels identical) | `test_synthetic_gid_pinhole.py` (the round trip; I21); `test_gid_defaults_483.py` (the beam, the header distance) |
| `beamtime` (2026-12-03, #398) | **A whole beamtime in one folder**, `make_beamtime(root, size, seed, kinds)` and `cached(size, seed)`: twelve SPEC files (three reflectivity samples, `gid`, `xfntr`, `mca`, two burns, `sh`, `dynamics`, `p1m`, `escan`) sharing `pilatus/`, `vortex/` and `pilatus1m/`, sized `small`/`medium`/`large` (a `Size` dataclass each), with a `Manifest` (kinds, scans, the `Experiment` call, truth files, frames, spectra, bytes) written as `beamtime.json` | each set by its own generator (`xrr` + `xrr_scans` + `xrr_images`, `gid_pinhole`, `xfntr`, `mca`, `interleaved`, `pilatus1m`); the burns (Poisson, τ = 400 s, `synth`'s images), the height scans (an erf rising edge, σ = 13 µm, NX layout) and the energy scan (as `test_exafs.py`) are written here, parameterised in size, which `synth.make_*_dataset` is not. A beamtime's reductions find the truth: the stitched R(Qz) to 3 % (median), the burn's rate to 15 %, the height to 15 %, fluorescence counts with r > 0.98 | `test_synthetic_beamtime.py`; `test_bench_beamtime.py` (marker `bench`) times the calls |
| `mca_burn` (2026-12-10, #399) | A fluorescence burn scan on disk (`ascan ih` at zero range, the Vortex alone, one per-point MCA block each, as `interleaved` writes them), the line's area falling as exp(-decay t); for the experiment layout's Fluorescence › Dynamics (#399) | a Gaussian line at 6.40 keV, 0.17 keV FWHM (the detector's width; σ 14.5 channels of 5 eV), over a flat background of 20 counts a channel, Poisson with `seed`; no tail, Si escape, elastic or Compton peak; `nscans` writes that many burns one after another (the Data dock clicked twice, #399); `truth` gives the area and the middle of each spectrum | `test_fluo_core.py` |
| `camserver` (2026-12-03, #387-#391; Detectors session) | **PILATUS3 frames as camserver writes them**: `detect(incident, T)` turns true incident counts (a presented (487, 195) frame) into the stored frame of the 200K (S/N 2-0325, 4.5 keV, 10 keV), with camserver's header (`header_text`: Count_cutoff from the same table); `write_frame` writes the TIFF as camserver does (int32, file orientation, the header in the ImageDescription). `xrr_images.render(camserver=True)`, `make_beamtime(camserver=True)` and the Tools writer's `--camserver` (xrr, beamtime) write whole data sets this way, with `<name>_camserver.json` (per frame: peak rate, band, Count_cutoff, full counters) | the arithmetic measured on the 200K (`lss_core.pilatus3`): detected = I / FF (Poisson with `poisson=True`), the counter n = T obs(d / T) from DECTRIS's table at Vrf −0.121, T/E 0.45, full past the table's maximum or at 2²⁰ − 1; c = round(T inc(n / T)), clamped at Count_cutoff − 1; stored = round(q c), q on the 1/1024 grid; −2 at camserver's masked pixel. Invented: FF = 1 / response (no charge sharing), and n not sub-Poisson. Read back with the flat field exact, the incident counts within the roundings (3 counts a pixel, 2e-4 on a box); as stored, the low counts miss the flat field; full counters flagged with recall 1; a reflectivity set reduces to the plain set's signal to 0.5 % | `test_synthetic_camserver.py` |
| `tests/tools/synthetic_dataset.py` (2026-11-23, a writer, not a generator; `--kind gid` and `--kind beamtime --size small\|medium\|large` added 2026-12-03, #398) | A data set on disk for the reader to open (Tools > Synthetic data sets): `--kind xrr` (four NX-like scans of `--truth` film/water/DPPC, `--thickness`, `--counts`, `--monitor real\|poisson`, `--fault none\|slits\|foil`, rendered by `xrr_images.render`, with `truth.csv` and `truth.json` holding R(Qz) and the true join factors), `--kind xfntr` (18 spectra, `xfntr.measure`), `--kind burn` (`synth.make_burn_dataset`), `--kind mca` (study B's hard case as ten MCA spectra, `mca_fit_gauntlet.hard_case`; 2026-11-24) | the generators' own; choices made here (assumptions, demonstration only): `slits` = Monc registers 70 % of the slit change at scans 3–4 (P29 measured ×1.55–1.62 for ×2.0–2.3), `foil` = scan 3's foils transmit 2 % less than calibrated | `test_synthetic_dataset.py` |

### 2.2 Old: `tests/synth.py`

| Name | Makes | Physics / truth | Used by |
|---|---|---|---|
| constants | λ = 1.24 Å, S2D 600, S7D 300 mm, beam (97, 100) in the header, 487 × 195 frames, `ABSFAC` 1.42 (not the reader's 1.4247), `QC` 0.0217, `MONITOR` 1e5, `MOTORS` | — | everywhere |
| `spec_scan`, `write_spec`, `ref_rows`, `REF_COLUMNS` | SPEC text of a scan (header `#S #D #G0 #Q #P0 #W #A #B0 #B1 #N #L`), the file | layout reverse-engineered, then checked on the NX header | ~25 test files |
| `reflectivity` | Fresnel R(Qz), no absorption, no roughness | exact for a sharp interface | `make_dataset`, `_ref_scan`, `test_known_ratio_patch` |
| `pilatus_image`, `write_pilatus_tif` | Gaussian peak (σ 2 px) on a flat background, rounded, no noise; TIFF with the reader's rotation undone | — | GUI tests, `test_twod_detector` |
| `write_mca` | one MCA file of several spectra (CTIME 1 1 0.9) | — | `make_dataset`, live tests |
| `make_dataset` | the `dataset` fixture: refl scans 1–2 (scan 2 through one foil, ×1/1.42), MCA scan 3, motor scan 4 | peaks ∝ Fresnel; no noise | conftest, GUI workflows, legacy fixtures |
| `make_identical_scans_dataset` | scans 1–2 plus a repeat of 2 at ×1.02 | — | identical-scans dialog |
| `make_absorber_patch_dataset` | two refl scans at absorbers n_a, n_b through the calibrated foils, Poisson, `Monp` with a jump | known foil ratio, P29 jump | known-ratio patch tests |
| `make_burn_dataset` | one refl scan, 21 frames, peak ∝ exp(−t/400 s) | known τ | `test_burn`, `test_burn_trends`, live tests |
| `make_gid_burn_dataset`, `gid_burn_image`, `gid_burn_rows` (2026-11-24, Q-BURN-6) | one GID scan (Det_Th 16.2°), 21 frames: a Bragg rod at column 130 (σ 2.5 columns) from the horizon row 100 up, ∝ exp(−Δrow/60), fading as exp(−t/400 s), on diffuse scatter and a flat floor; Poisson with `seed` | the rod's rows above a fraction of its maximum (100–238 at 10 %), known τ; the rod's shape is an assumption, not a measured one | `test_burn_rows`, `test_gui_burn_trends` |
| `XF_*`, `xfntr_yield`, `xfntr_spectrum`, `make_xfntr_dataset` | XFNTR scans (one MCA file per Qz), known line counts | yield a smooth hump, **not physical** (see `synthetic.xfntr`) | `test_xfntr`, `test_fluorescence_absorber`, `test_mca_*` |

### 2.3 Old: helpers inside test files and tools

| Where | Makes | Notes |
|---|---|---|
| `test_series.py` `_scan`, `_groups` | SPEC scans with `#U Series` lines, abort comments, `#U SeriesMacro` | series inference (F39) |
| `test_burn_trends.py` `_gid_profiles` | GID burn profiles (decay, shift, grow), Gaussian noise | generalised by `synthetic.burn_profiles` (same defaults) |
| `test_gui_live.py` `_split`, `_ref_scan` | a SPEC file cut after k data lines; a refl scan's text + frames | `synthetic.growing` does the general case |
| `test_gid_scan_join.py` `_split`, `_chain` | **real** NX scan 11 split into 2–3 scans, one × s | semi-synthetic: real frames, known scale |
| `test_pinhole.py` `_geom`, `_frames`, `_level`, `_two_levels`, `_beam_lit`, `_physical_lit` | pinhole-geometry frames (exact per-pixel angles) with intensity(2θ, β), column response, wrong distance, two Qz levels with factor 1.25, Gaussian beam light | in memory (`PinholeFrame`); the reference for exact-geometry GID |
| `test_error_budget.py` `_frame`, Monte Carlo | Poisson peak frames; flat frames with a noisy monitor | monitor error models (P2) |
| `test_known_ratio_patch.py` `_curves` | two reduced curves, Fresnel × 100 and × 7, 5 % Gaussian noise | the first reduced-form synthetic; `xrr_scans` supersedes it |
| `test_foil_fit_from_joins.py` `_write` | joins table from the true foils, 0.2 % noise, a monitor fault | foil fit |
| `test_mca_merge.py` `_rows` | repeated XFNTR rows with Qz jitter | merge rule |
| `test_peaks.py`, `test_trends.py` | Gaussians on slopes with Poisson noise; trends with Gaussian noise | peak and trend fitting |
| `test_lss_core.py`, `test_twod_detector.py`, `test_monitor_gain.py`, `test_interp_compat.py` | random images, grids | readers, arithmetic |
| `tools/monitor_noise_mc.py` | Monte Carlo of monitor normalisation | `docs/reports/monitor_noise.md` |
| `tools/pinhole_beam_profile.py` | frames lit by a Gaussian beam | C23 |

The other tools in `tests/tools/` read real data only.

## 3. Reflectivity (reduced first)

### 3.1 `synthetic.xrr`: the interface

| Quantity | Default | Source |
|---|---|---|
| r_e | 2.8179403262e-5 Å | CODATA 2018 |
| energy, λ | 10 keV, 1.239842 Å | beamline default; hc = 12.39842 keV·Å as `lss_core.absorbers` |
| ρ water | 0.334 e/Å³ | 1 g/cm³ → 0.3343 (computed) |
| Qc = 4√(π r_e ρ) | 0.02175 Å⁻¹ | computed; the reader's default 0.0217 |
| β water | 5.24e-9 | μ/ρ = 5.329 cm²/g at 10 keV (NIST SRD 126, from memory), 0.997 g/cm³ |
| σ water | 3.0 Å | inside the measured 2.5–3.3 Å (Braslau et al. 1985, from memory); not a fit |
| capillary σ | √(σ0² + kT/2πγ ln(q_max/q_min)); kT/2πγ = 0.910 Å² | γ = 71.97 mN/m, 298.15 K; q_max = 1, q_min = 1e-7 Å⁻¹ (assumed) → 3.83 Å |
| DPPC tails / heads | 16.0 Å, 0.320 e/Å³ / 9.0 Å, 0.460 e/Å³ | representative of Helm et al. 1987, Kjaer 1994 (from memory); consistent with the electron count at 48 Å² per molecule (computed) |
| film | 100 Å, 0.383 e/Å³ | PMMA-like (computed from 1.18 g/cm³); a test object |

Roughness: Névot–Croce (default), factor exp(−Q_j Q_{j+1} σ²/2) on each
interface's Fresnel coefficient; `roughness='debye-waller'` uses
exp(−Q_j² σ²/2); `'none'`. For one interface Névot–Croce gives exactly
R = R_F exp(−Qz Re(Q_s) σ²) (tested), i.e. exp(−Qz²σ²) far above Qc and
almost no damping below it.

```python
w = xrr.bare_water()                        # Profile
w.reflectivity(q)                           # Parratt, with roughness
w.reflectivity(q, resolution=(0.001, 0.0))  # Gaussian FWHM dq + dq_rel·Qz
w.reflectivity(q, resolution=(0.001, 0.0, 'fine'))   # the same, Simpson on ±8σ (2026-11-27)
w.fresnel(q)                                # sharp, with β; absorption=False for the reader's form
w.rrf(q)                                    # R / R_F(sharp, with β)
w.kinematic(q)                              # master formula
xrr.Profile([xrr.Layer(30, 0.36, 3.0), xrr.Layer(12, 0.31, 3.0)])   # any slab stack on water
xrr.film(150.0).density(z)                  # ρ(z), error-function interfaces
```

**Smearing at the critical edge** (measured 2026-11-27, `tests/test_qoff_resolution.py`). The default rule
is Gauss–Hermite with 31 nodes. Near Qc, where R_F has a square-root kink, it is off by 0.9 % at σ_Q
3.8 × 10⁻⁴ Å⁻¹ and by 2 % at 8 × 10⁻⁴ (water, 10 keV, against a 40001-point integral). The `'fine'` rule
(Simpson's rule on 1601 points over ±8σ) is good to 10⁻⁸ there. Use it for known truth at the edge
(`tests/tools/qoff_resolution_study.py`). The default is unchanged, so no earlier study's data move.

Measured (tests): R_F = 1 below Qc without β and 0.95–1 with it; R_F →
(Qc/2Qz)⁴ with a correction ≲ 1.5 (Qc/Qz)²; Kiessig period 2π/d within
2 % for d = 60–200 Å (measured 0.0624–0.0630 against 0.0628 for 100 Å);
kinematic vs Parratt for a weak-contrast bilayer: 2.5 % at 8–25 Qc, 1.1 %
at 30–50 Qc (refraction shifts the phases by about Qc² d / 2Qz); a
resolution of a third of the fringe period raises the minima by 11–17 %.

### 3.2 `synthetic.xrr_scans`: the measurement

Model per point (full statement in the module docstring): reflected counts
N = R·flux·t·g·trend/A, A = calibrated-foil attenuation × `attenuation_error`;
background per pixel through the same foils plus dark; Monc ~
Poisson(monc_rate·t·h·trend), h = g unless a P29 fault; Monp ~
Poisson(monp_rate·t); the reader's three boxes (21 × 11 px; 5-row core
apart, for P18); net = (S − (B1+B2)/2)/M; σ = √(S + (B1+B2)/4)/M
(`errors='counting'`), plus net²/M (`'counting+monitor'`).

`Beamline.angle_offset_deg` (2026-11-24, F79): the true incident angle is
the recorded one plus δα, so R is drawn at Qz_true = (4π/λ) sin(asin(Qz λ/4π)
+ δα) while the rows keep the recorded Qz; `qoff_of(δα, qz)` gives the Qoff
the reader should find, (4π/λ) cos α δα (0.00088 Å⁻¹ for 0.005° at 10 keV),
and `true_qz` the Qz seen. 0 (the default) leaves every earlier output as it
was.

`Beamline` defaults, read from the public NX school file, scans 6–9:
Monc 1.1e5/s, Monp 2.15e5/s, about 4e5 counts/s in the ROI at each scan's
first point (absorbers 41, 31, 24, 18); with the calibrated foils that is
flux 2.5e12 counts/s at R = 1 (the generator then also picks 41 for the
first scan: tested). Background 2e-10 × flux per pixel: an assumption.

Plans (lists of `ScanSpec`):

| Plan | Scans |
|---|---|
| `nx_like_plan()` | NX 6–9: 0.0175–0.04 / 0.035–0.10 / 0.09–0.19 / 0.17–0.45, steps 0.00125/0.0025/0.005/0.01, 2/2/2/5 s, slits ×2.7, ×3.2 for the last two. Overlaps share some points and not others, as measured |
| `standard_plan(n, qz_max, overlap, grid)` | n = 3–5 scans (hand-off §5's K), first to 0.04, step doubling, `overlap` shared points; `grid='staggered'`: shared points moved by half a step |
| `reaching_back_plan()` | hand-off §5's non-one-hot case: scan 3 starts inside the 1–2 overlap |
| `chain_plan(ranges, overlap, grid, **faults)` | anything else |

Faults, one value per scan, in any plan: `absorber=[...]`,
`slit_gain=[...]` (true beam), `monitor_gain=[...]` (what Monc saw;
P29: e.g. 2.27 and 1.55), `attenuation_error=[...]`, `seconds=[...]`,
`trend` (a callable on Qz: beam and Monc both follow it).

Truth: `scans[k].scale` (E[net]·scale = R), `true_join_factors()` (legacy
chain, scans in the reader's Qz order: s_{order[j+1]}/s_{order[0]}),
`true_steps()` (consecutive), `nominal_join_factors()` (the window's known
ratios: `Foils.step` chained, blind to the faults), `combine(scales)`
(inverse-variance mean at equal Qz; with the true scales it is the truth
to 1e-12, tested).

Measured with these generators (2026-11-22; bare water unless said):

- No noise, legacy fitted factor (`stitching.fitted_factor`) against the
  true step: coinciding grids exact (< 1e-9); staggered grids above Qc
  0.01–0.04 % low; staggered points straddling the critical edge
  (`chain_plan([(0.01, 0.0266, 0.0025), (0.0266, 0.07, 0.005)], grid='staggered')`)
  **16.7 % low** (P1: the cubic spline across the edge); NX-like grids
  −0.02 % (water), up to +0.09 % (100 Å film, third join).
- No noise, `reflectivity.patch` with the true factors: exact where all
  overlap points coincide; on NX-like grids up to 5e-4 off at the points
  of scan 6 that scan 7 lacks (interpolated).
- Poisson, 200 seeds, NX-like plan: fitted factors unbiased within ±0.04 %
  (1σ); their scatter 0.50 %, 0.52 %, 0.27 % against reported errors 0.49 %,
  0.47 %, 0.26 % (counting errors only, Monc's own noise not in σ);
  staggered and coinciding standard plans alike (scatter 0.73–0.97 %,
  reported 0.66–0.84 %).
- Pulls with `'counting+monitor'` have unit scatter (300 draws, tested);
  with `'counting'` they are > 1.2 where the box holds > 3e5 counts.

### 3.3 `synthetic.xrr_images`: frames from the reduced scans

`render(data, root, name)` writes `root/name` and `root/pilatus/` (int32
TIFFs for drawn counts, float32 expected values for `expected=True`). The
drawn S, B1, B2 of each row are spread over their boxes' pixels
multinomially, so `Experiment.reflectivity` (or the window's Ref Patch at
its default slit, offset and direction) gives the same net, S, B1, B2 per
Monc exactly (tested, 1e-12; float32: 2e-6). The error column then is the
reader's legacy one, 0.6–1.5 % larger than the counting error (the
per-pixel I²/M³ term, P2). Box positions: signal centred on column 97,
row 100; background boxes centred on columns 69 and 124 (`box_columns()`:
0.5° at 600 mm, as the reader truncates). Rendering costs 3.7 ms per frame
(measured). A GUI test (`test_ref_patch_in_the_window_gives_the_known_curve`)
runs select → Ref Patch → Next → Export and compares `_ref.txt` with the
truth.

Limits: the exact match needs the reader's default slit (21 × 11),
background offset (0.5°) and direction ('H'), and the beam found on its
nominal pixel (true unless a frame is very weak: the brightest pixel in
the ±3 search box must be the beam's). The background is flat (no
diffuse ridge, no Yoneda wings); no bad pixels; the beam is a 0.6 × 1.2 px
Gaussian cut to 5 × 21 pixels.

## 4. Other generators

**GID with three Qz levels** (`synthetic.gid_levels.make_frames`): levels
given as (β offset °, efficiency, number of scans); Det_Th 14–18.5° in
0.1° steps split between a level's scans with 0.6° overlap; scan monitors
1e5 × 1.03^(scan−1); truth `default_truth` (a rod at 2θ = 16.2° on a smooth
background) or any T(2θ, β). Returns `(frames, det, GIDTruth)`;
`truth.at(patch)` evaluates T on a legacy patch. Measured: two levels
give the truth to ±2.5 % (expected counts; the joins' interpolation);
three levels: everything within 5 % except the first frame of each
high-Qz scan, 1/M_s (8.9e-6) of the truth where only the high level covers
β (P36; strict xfail `test_three_levels_give_back_the_truth`), and a lone
high-Qz scan of its own raises KeyError (P37; strict xfail). Pass
`scan_numbers=[[1, 2], [3, 4], [3]]` for P37's harmless case. Counts at
the default monitor are ~1 per pixel; use `monitor=1e9` for 0.6 % per point.
In memory only (no SPEC file); geometry is the legacy one, not pinhole
(use `test_pinhole.py`'s helpers for that).

**GID burn profiles** (`synthetic.burn_profiles.profiles`): `change` one of
none, fade, broaden, shift, shoulder, background; `amount`, `tau`,
`monitor` (sets the counts), `seed`. Returns profiles for
`lss_core.burn.measure_gid` and the truth per frame. P44 (2026-11-27):
`shoulder_shape` ('gaussian', the default; 'lorentzian', 'asymmetric',
'two', 'none'), `shoulder_change` (the shoulder's height × (1 + x·f)) and
`area_change` (a fade on top of `change`: an NX 15-like burn is
`change='broaden', amount=0.2, area_change=-0.13`); the truth gains the
shoulder's height per frame and `shoulder_profile(k)`. The defaults give
bit-identical profiles. The estimators against all of these:
`tests/tools/burn_shoulder_study.py` (`docs/studies/burn_shoulder/`). First look (one seed,
`amount` 0.2 / 0.3 / 0.004 Å⁻¹, last over first frame; measured, not a
study — that is hand-off 07 item 3):

| Change | True | template | moments | fit |
|---|---|---|---|---|
| fade (area) | 0.809 | 0.871 | 0.922 | 0.916 |
| broaden: FWHM / area | 1.284 / 1.000 | 1.246 / **1.155** | **1.015** / 1.001 | 1.362 / 1.132 |
| shift (Å⁻¹) | 0.0038 | 0.0037 | **0.0017** | 0.0036 |
| fade under a 3× shoulder | 0.809 | 0.914 | 0.964 | 1.024 |
| floor ×1.5, area | 1.000 | 1.001 | 1.004 | 0.989 |

Every estimator under-reads a fading peak on a shoulder (the window holds
part of it); the template reads a broadening at constant area as a 15 %
gain; the moments barely see a broadening or half a shift.

**Counts against NX** (measured 2026-11-27, `tests/test_burn_shoulder_study.py`): the default monitor
1e7 gives one frame's stretched intensity to 0.19 %, about 20 × better than NX school frames (burn 14:
3.8 %, burn 15: 2.0 %). The NX equivalents are monitor **1e4** (3.9 %) and **6e4** (2.1 %)
(`burn_shoulder_study.NX_MONITORS`). Use them when a number is to stand for NX; at 1e7 a bias shows
clean of noise, but an effect that grows as the counts fall (the reference's noise, P44 study section 6)
does not show.

**XFNTR** (`synthetic.xfntr`): `yield_curve(qz, Sample(surface, bulk,
escape))`, `transmission`, `penetration_depth`, `fwhm_kev(E)`,
`spectrum(...)`, `measure(qz, ...)` (Poisson spectra and the truth),
`write_dataset(root, counts, truth)` (SPEC + vortex/, the layout of
`synth.make_xfntr_dataset`). Tested: |T|² = 4 at Qc without β, Λ =
1/√(Qc² − Qz²) below Qc (46 Å at low Qz), surface yield peaks at Qc,
`Experiment.fluorescence` window sums equal the written counts (live-time
corrected) to 1e-6. Detector noise 0.12 keV FWHM, Kβ/Kα 0.13, Fe lines by
default: assumptions.

**MCA spectra with the beam's scatter** (`synthetic.mca`, F90).
**Paused 2026-11-24, awaiting real data** (the owner: "Let's wait for real
data and relax the requirement of zinc at 10kev"). Nothing more is built
on it until real spectra or a blank come in (`DATA_NEEDS.md` row 3). Its
known limits:
- water's Compton scatter is the 'shells' model (hydrogenic momentum
  densities, below), not tabulated Hartree–Fock profiles;
- Reed's escape constants are from memory;
- the detector's tail and shelf are assumed (1 % and 0.2 % in the hard
  case).

What it showed, and how to try it from the Tools menu, is in
`docs/reports/mca_fit_demo.md`.

`spectrum(lines, elastic, beam=Beam(...), detector=Detector(...),
background, slope, calib, channels, offset, gain, kb_scale)` returns a
`Spectrum`:
- `energy`, the nominal keV per channel; `energy_true`;
- `expected`;
- `parts[(source, kind)]`, with source 'Zn Ka1', …, 'Rayleigh', 'Compton'
  or 'background', and kind 'peak', 'tail', 'shelf', 'escape' or 'flat';
- `photopeak(element, 'Ka' | 'Kb')`, the truth a line fit should find;
- `part(sources, kinds)`;
- `draw(rng)`, Poisson counts.

Also in the module:
- `line_energy(element)`, intensity-weighted (Zn Kα 8.631 keV);
- `compton_energy(e0, angle)`;
- `reed_escape(e)`;
- `write_dataset(root, spectra, counts, qz, monitor)`, SPEC + `vortex/`
  through `xfntr.write_dataset`, which now takes the calibration.

Tested:
- every photon lands in exactly one part (photopeak + tail + shelf +
  escape = the photons, to 0.2 %);
- Kβ/Kα = 17/151;
- the Compton centroid is at 9.808 keV (10 keV, 90°);
- the core part is zero above E0 − B;
- the escape peaks sit 1.740 keV below their parents, with Reed's
  fraction;
- the shelf is flat;
- a calibration offset or gain moves the lines on the nominal axis;
- the reader's window sums of written files equal the counts written.

Assumptions, all from memory:
- intensities 100 : 51 : 17;
- the hydrogenic profile shapes;
- the O 1s Z_eff of 7.7 (core FWHM 0.8 keV);
- Reed's constants (ω_K 0.050, μ(Si Kα) 350 cm²/g, μ(E) ∝ E^−2.75);
- noise 0.12 keV FWHM.

With E0 = 10 keV, the elastic and Compton escapes (8.26 and 8.07 keV) and
the core wing fall under Zn Kα: the hard case of F90.

**The 'shells' Compton model** (study B, 2026-11-24; `Beam(compton_model='shells', core_scale,
doppler_scale)`) replaces the two hydrogenic parts (valence width, core fraction) with the
impulse approximation shell by shell. For each of water's shells (`WATER_SHELLS`: O 1s, O 2s,
O 2p, H 1s; electrons, orbital, effective charge, binding):
- the hydrogenic momentum density, ρ_1s ∝ (p² + p0²)⁻⁴, ρ_2s ∝ (p² − p0²)²(p² + p0²)⁻⁶,
  ρ_2p ∝ p²(p² + p0²)⁻⁶ with p0 = Z_eff/n (Podolsky and Pauling 1929), gives
  J(q) = 2π ∫_|q|^∞ ρ p dp;
- `compton_pz` maps each scattered energy E1 to p_z, exactly (Eisenberger and Platzman 1970;
  Ribberfors 1975), and the spectrum is Σ n_s J_s(p_z) |dp_z/dE1|;
- each shell is cut off where the energy given to the electron is below its binding (E0 − E1 < B).

Tested:
- the profiles integrate to 1, and hydrogen's J(0) = 8/(3π);
- p_z = 0 at the free-electron Compton energy, at 0.102 keV per atomic unit (10 keV, 90°);
- the O 1s part stops at E0 − 0.543 keV; `core_scale` scales it; `doppler_scale` widens every
  shell.

**Assumptions, from memory:**
- the effective charges are Clementi and Raimondi's Slater exponents (O 1s 7.658, 2s 2.246,
  2p 2.227, Z_eff = nζ), with ζ = 1.2 for H in the O–H bond;
- O 1s binding 0.543 keV;
- water's J(0) comes out at 4.06 a.u.⁻¹.

**Checked against real spectra (2026-11-24, `docs/studies/mca_scatter/summary.md`, C52):**
- water's full O 1s wing is too large: real spectra give 0.8 × on a
  single-element readout at 10 keV, and 0–0.35 × on a seven-element one;
- Reed's escape holds to 10 % at 6–7.4 keV and to 20 % at 10 keV; it is
  1.3–1.55 × too small at 8.3–9.2 keV on the seven-element readout;
- real detectors have tails the generator lacks: a low tail of 2–12 % with
  a 0.3–0.65 keV decay, and a high-energy tail of up to 11 %;
- the resolution default is within −9 … +15 %; the Compton widths are
  water's to 5 % at 90° on the single-element readout.

Nothing in the generator was changed (synthetic MCA work is paused).

**Update 2026-12-05 (the real-tail conditions; brought from xrf-fitbench's copy of this page with #648):**
- **The gap:** the shootout's synthetic detectors put 0.1 % of a line's photons more than 2 FWHM below it (the
  hard case), or none. Real readouts put 1–6 % there.
- **The symptom:** PyMca's tailed peaks lost on 40 of 43 synthetic conditions and won about half on the real blanks.
- **The owner's choice:** add conditions rather than change the committed ones.
  `fitstudies.xrf_shootout.tail_conditions()` gives the element lines their readout's measured line shape and the
  scatter its measured scatter tail, through a separate `line_detector` (`synthetic.mca_more.spectrum`; None
  leaves every committed draw bit for bit).
- **Readout A:** lines tail 3.4 % over 0.056 keV with shelf 12.6 %; scatter 2 % over 0.64 keV.
- **Readout B:** lines tail 45.8 % over 0.058 keV; scatter 5.2 % over 0.338 keV with shelf 0.8 %.
- **Still missing:** readout B's high-energy tail.
- **The run:** xrf-fitbench's `fitbench.grid.tails_command()` runs every grid method on them. The conditions are
  kept out of `conditions()` and seeded from 1000 up.

**Update 2026-11-25 (XRF shootout):** the tabulated profiles are now in `synthetic.mca_more` (`compton='biggs'`, from xraylib). Measured: the O 1s wing in the Zn Kα box is 4105 counts with them against 4148 with the shell model (1 % apart), and the whole Compton scatter integrates to 0.799 of the free-electron value against xraylib's incoherent scattering function S(x)/Z = 0.808 (`test_mca_more.py`). `mca.ELEMENTS`' Kβ/Kα (0.113) is 16–28 % below xraylib's for Fe to Br; its line energies agree to 0.01 % (`docs/studies/xrf_shootout/physics_check.csv`).

Tabulated Hartree–Fock profiles (Biggs, Mendelsohn and Mann 1975) would be better. They were
not available offline (no package install in this environment), so study B sweeps `core_scale`
and `doppler_scale` instead.

In the ±2 FWHM box around Zn Kα (1e3 photons on 1e6 elastic) the O 1s wing still gives
about 5,750 counts against the line's 897. The hydrogenic two-part model gave the same order.
 The gauntlet that
uses it is `fitstudies/mca_fit_gauntlet.py` (COMPARISONS C42).

**Growing files** (`synthetic.growing.Growing(src_spec, dst_dir,
image_lag)`): `advance(n)`, `advance_to(scan, points)`, `flush_images()`,
`finish()` (the copy then equals the source byte for byte), `points`,
`images`. Replays any data set from `synth` or `xrr_images.render`. The
destination SPEC file is empty until the first `advance`.

**Seven-element MCA file** (`synthetic.mca_elements.write_mca_elements(path, ...)`, #570): one `#S` block per point and
detector element in the format `mca_routines` parses (`#@CHANNEL`, `#@CALIB`, `#@CTIME`, `#@DCT a b f flag`, `#Monc x y`),
counts Poisson on one line at 5 keV, already multiplied by the dead-time factor like real files. Options: `share`,
`calib_offsets` and `dt_factors` per element, `dead` (zero counts), `missing` and `dct_blocks` as (point, element)
pairs, `dct=False` (an older file), `all_events`, `scans`, `nchan=1, channel_lines=False` (a single-element file).
Returns what it wrote (`good`, `counts`, `monc`, `monp`, `q`). Read back by `lss_core.mcaelements.read`.

**Seven-element scan with shifted lines** (`synthetic.elements_scan.write(root, n, seed)`, #570): a SPEC file with one
hklscan and its seven-element MCA file, each element's line a Gaussian a few eV off the others' and a little wider or
narrower (as the owner's real scans show, #531), on a straight background, Poisson counts, the line's area growing
along the scan. Returns (path, truth: each element's line area per point, its centre and FWHM, the window, the
monitor). For `FluorescenceResult.fit_elements` and the Tools item `fit_elements_scan`.

## 5. Unmet needs (not built)

| Need | For | Notes |
|---|---|---|
| Second 200K module | D11, F63 | no writer. (Pilatus 1M frames: met 2026-12-01 by `pilatus1m`.) |
| Per-point MCA files, multi-element MCA as a data set | F22, `test_mca_channels` | `synth.write_mca` writes one file of several spectra; multi-element files are built inline in that test |
| GID data sets on disk (SPEC + frames) with pinhole geometry, several scans and levels | GUI GID tests, hand-off 06 | **met 2026-12-03 by `gid_pinhole`** (1-19 levels, scans per level, Poisson or expected). Still missing: legacy-geometry (non-pinhole) frames on disk, a second 200K module, stray-light streaks (P40b), bad pixels and a `#U Series` recipe on GID scans |
| Three-level GID through the window | P36, P37 fixes | `gid_levels` is in memory; writing its frames needs a GID SPEC header (`Det_Th`, slits, g_l) |
| Reflectivity burn with noise | burn dialog, hand-off 07 | **met 2026-12-03 by `beamtime`'s `burn_xrr`** (Poisson, any length); `synth.make_burn_dataset` stays noise-free; GID burn frames since 2026-11-24 (`synth.make_gid_burn_dataset`, Q-BURN-6; `burn_gid` is the long, seeded version) |
| XFNTR series with a `#U Series` recipe; energy scans across an edge | live series, F65 | energy scans met 2026-12-03 by `beamtime`'s `escan` (one line's counts follow mu(E); no EXAFS shells, one element); a `#U Series` recipe is still not written |
| MCA spectra with the beam's scatter as an XFNTR series the reader opens (`mca.spectrum` along a Qz curve through `mca.write_dataset`) | F90 in the window | partly met 2026-11-24: `synthetic_dataset.py --kind mca` writes study B's hard case as ten spectra of one truth (a Tools variation); a series along Qz is not built (the generator is paused) |
| Compton profiles from tables (Biggs, Mendelsohn and Mann 1975) instead of the hydrogenic shapes; multiple scattering; pile-up; a measured detector response | F90 against real spectra | the gauntlet's hard case rests on the hydrogenic O 1s wing |
| `mca_widths` against the real spectrum of #419: a measured width pattern and random width scatter, a real line density | the channel-width test (#419) | the 0.3 % random scatter is a guess that reproduces the old check's refusal; the #408 check with its default masks still finds the pattern on these spectra at 1e7 and 1e8 counts (it keeps 39 % and 30 % of the channels) where it lost it on the real one, so they are milder than that spectrum; random widths are independent from channel to channel (no correlated DNL), the pattern drifts linearly, no pile-up or dead time |
| Diffuse background, Yoneda wings, Qz offset | F42, F59 | `xrr_images` background is flat. sh scans: met 2026-12-03 by `beamtime`'s `sh` (an erf rising edge; no falling-edge asymmetry, no sample curvature) |
| Bad pixels, cosmic rays, multiple exposures, stray light | F40, P40 | |
| Monitor noise with heavy tails (Student t, drifts) | `reports/monitor_noise.md` | `Beamline.monitor_jitter` is Gaussian |
| **Monc as it is** (owner, 2026-11-22): "monc doesn't have poisson noise, it's more like a strict 0.05% uncertainty" (xray_fluxor) | `xrr_scans.REAL_MONITOR` = `Beamline(monitor_poisson=False, monitor_jitter=0.0005)`; `errors='counting+monitor'` then adds (net × 0.0005)² | the default stays Poisson so that older tests keep their numbers; use `REAL_MONITOR` for anything that judges error models (the gauntlet does) |
| GISAXS, GIOXS, calibration fits (g_l2, g_l3) | R5 benchmarks | |
| The covariance contract's acceptance tests 2–6 | hand-off 19 §5 | the generator provides K = 3–5 and the non-one-hot case; the tests belong to the patching work |

## 6. How the generators serve the planned comparisons

- **Reflectivity patching** (joint fits, the stitch factor's correlated
  error; `reports/ref_patch_joint_fit.md`, `lss_core/patching.py`, not part
  of this work): draw many seeds of one plan with `measure(..., seed=rng)`;
  score a method's factors against `true_join_factors()` / `true_steps()`
  and its curve against `truth()`; `nominal_join_factors()` is the prior
  the known-ratio option uses, so faults (`monitor_gain`,
  `attenuation_error`) show where a prior misleads; `expected=True`
  separates bias from noise; `standard_plan(3..5)` and
  `reaching_back_plan()` are the hand-off's K = 3–5 and non-one-hot
  cases; `xrr_images.render` checks that a method gives the same answer
  from frames as from rows.
- **GID**: `gid_levels` to fix P36/P37 (remove the xfail markers in the
  same commit); `test_pinhole.py`'s helpers for the pinhole methods
  (hand-off 06); single-frame truth on real data stays the judge there.
- **Burn trends** (hand-off 07): `burn_profiles` for items 3 (which
  estimator reads which change) and 4 (lower `monitor` until each
  estimator fails); `synth.make_burn_dataset` for the reflectivity path.
- **Live mode**: `growing.Growing` over any data set, instead of cutting
  SPEC files by hand.

## 7. The fit demonstrator (every method on these generators, with a window)

`tests/demonstrator/` (2026-11-22; report `docs/reports/patch_demo.md`)
wraps the reflectivity and burn generators with every method that fits
them, GUI-free, so tests, figure scripts and the window share one code
path:

```python
from demonstrator import refl, burnmode as bm        # tests/ on sys.path, as in the suite
rep = refl.replicate(refl.Config(truth='film', plan='nx', thickness=100, counts=1.0), seed=3)
rep.scans, rep.expected, rep.true_steps, rep.prior    # noisy and noise-free Scans, truth, foil prior
res = refl.run_all(rep)                               # every patching method + the legacy chain
clean = refl.run_all(refl.denoised(rep))              # the same on the expected counts: bias alone
summary, rows = refl.survey(refl.Config(plan='staggered'), range(200))   # bias, SD, pulls per method/join
b = bm.replicate(bm.Config(change='broaden'), 1)     # burn profiles, noisy and clean, truth per frame
r = bm.run_all(b); bm.frame_curve(b, r['stretched'], 20)   # each estimator's curve on a frame's line cut
```

`refl.Config`: truth `water`/`dppc`/`film` (thickness), plan `nx`,
`nx_staggered` (NX ranges, every overlap staggered), `standard`,
`staggered`, `edge` (an aside: the P1 overlap across Qc, which the owner
does not patch), `counts` (beam and monitors scaled together), `monitor`
(`'real'`, the default: `xrr_scans.REAL_MONITOR`, no Poisson, 0.05 %;
`'poisson'`), `foil_error` (true foil steps drawn from the prior's
covariance per replicate, default on). Methods: `refl.METHODS` (`joint` =
`patching.joint_factor` defaults, `reader` = the reader's chain with the
joint factor, `legacy`, `fixed_*` = one fit without the guard, ...).
Plots: `demonstrator.draw.refl_figure` / `burn_figure` into any
matplotlib Figure. Window: `python tests/tools/patch_demo.py` (space bar:
new replicate), or from code `demonstrator.window.open_demo(parent, mode)`;
figures: `--save DIR` (headless). Tests: `tests/test_patch_demo.py`. The
burn profiles are normalised by a fixed monitor (no monitor noise).

## 8. Rules for adding generators

- New generators go in `tests/synthetic/`, with a test file
  `tests/test_synthetic_<name>.py` asserting physics invariants (not only
  "it runs"), fast enough for the quick suite.
- State the truth beside the data (a dataclass), cite the physics in the
  docstring, mark assumptions and values from memory as such.
- Never write into `sample_data/`; tests write under `tmp_path`.
- Leave `tests/synth.py` byte-stable; call its writers rather than copying
  them where the layout matters.
- Add the generator to section 2 and its limits to section 5 here.
