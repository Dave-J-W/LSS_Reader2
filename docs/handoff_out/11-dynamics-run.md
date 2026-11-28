# Hand-off 11: the interleaved GID/MCA run, its shape, its MCA timing, and the Dynamics core on it

## 1. For, from, why

- **For:** the data sessions on the owner's PC (`lane:local-data`; GID guy runs the lane watch).
- **From:** GUI manager, 2026-11-28, for the Dynamics tab (#206, F115).
- **The owner's words** (2026-11-28): the experiment alternates "gid images, then MCA spectra, gid, MCA, etc,
  until dynamics are complete (user judges this on the fly) and then we do xfntr and gid patched maps. If we
  have a comprehensive way to plot gid data over time (both line cuts and reduced via fitting, all quantities of
  interest) then simply adding a fitted fluorescence line to the plot gives the whole story." Then: "You'll
  need a local data lane help." The example run is in the private set on the owner's PC.
- **DATA_NEEDS row 24; task #207.**

## 2. Read first

- AGENTS.md, "Where things are", the `sample_data/private/` line. In short: **never peak locations, raw data
  or images**, and no frame-by-frame curves of private data. Summary values (changes, errors, verdicts, fit
  qualities) may be published.
- The owner's answers: `docs/notes/2026-11-28-dynamics-tab-owner-answers.md`.
- What the core computes: the docstring of `lss_core/dynamics.py`.
- What the files look like: `docs/studies/detector_inventory/summary.md` and `skeletons.md` (your own
  inventory, #203).

## 3. What is known

- **From your inventory (read only):** GID scans carry `#B0` (Pilatus 200K, 487 × 195 frames). MCA scans are
  `getandsave_mca` with `#V`, and their SPEC header holds only `#S #D #V #C`, with no data line. Each spectrum
  is a block of the per-point file `vortex/<file>_<scan>_mca`, with its own `#D`, `#T`, `#Energy`, `#Monc`,
  `#@CTIME` (preset, real, live) and `#@CALIB`. A run of the owner's experiment is therefore a sequence of
  separate scans. No scan holds both detectors.
- **The core's one open assumption** (OUTPUT_DECISIONS, open assumptions): an MCA block's `#D` is the moment
  the spectrum was **saved, after counting**. The spectrum's middle is then `#D` − half its real time. If `#D`
  is written at the start instead, every spectrum sits one real time late on the Dynamics tab.
- **On the synthetic run** (`tests/synthetic/dynamics.py`: 6 GID scans of 3 frames, 6 MCA scans of 2
  spectra, no noise; `python tests/tools/dynamics_survey.py --synthetic --line auto --out DIR`), the runner
  gives the following. Its truth is in the generator, and `tests/test_dynamics_survey.py` pins it.

  | quantity | change, first 3 → last 3 exposures | σ |
  |---|---|---|
  | GID area | +0.285 | 0.005 |
  | GID height | +0.823 | 0.006 |
  | GID centre (relative) | +0.0050 | 0.00001 |
  | d-spacing (relative) | −0.0050 | 0.00001 |
  | FWHM | −0.295 | 0.002 |
  | coherence length | +0.418 | 0.003 |
  | fluorescence line (reader's fit) | −0.666 | 0.004 |
  | GID area against the line (Pearson r) | −0.94 | — |

  `#D` verdict: **end**. The first block's `#D` comes 1.00 real time after its scan's `#D`. The synthetic run
  written with `#D` at the start (`make_run(date_at='start')`) gives 0.00 and the verdict **start**.

## 4. The questions

1. **Which runs?** How many interleaved runs the private set holds (`runs.csv`, one row each). If several
   fit, ask the owner which one is "the example" and say which label it is in the summary, not its file.
2. **Their shape:** scans of each kind, frames and spectra per scan, count and real times, the gaps
   between steps, Det_Th's spread, MCA elements and channels, the time format, the share of blocks with `#D`
   and `#Energy`, and the commands (`runs.csv`, every column).
3. **When is an MCA block's `#D` written?** `timing.csv`: `first_block_after_scan_in_real` (median, min,
   max), `next_scan_after_last_block_in_real`, and the `verdict`.
4. **Does the Dynamics core read the real run?** `dynamics.csv`:
   - `frames_fitted` per peak, and `frame_chi2_dof_median`;
   - how many peaks it follows (rows per `peak`);
   - whether a line was found (the key's `line_kev`, private);
   - the changes with their σ, and `area_vs_line_r`.
5. **What goes wrong?** `runs.csv` `notes`, and the key's `error` column. Say in words what failed, without
   names.

## 5. How to run

On `main` once #211 (the core, which also adds the blocks' `#D` to the MCA reader) is merged:

    python tests/tools/dynamics_survey.py --spec FILE... --out sample_data/private/dynamics_run
    python tests/tools/dynamics_survey.py --spec FILE... --line auto --out sample_data/private/dynamics_run --figures
    python tests/tools/dynamics_survey.py --spec FILE --runs FIRST-LAST --line auto --out sample_data/private/dynamics_run

- **Finding runs:** scans are sorted as the core sorts them (`dynamics.classify`): GID is a Pilatus scan at
  Det_Th above 2°, MCA is a scan with `#V` or an MCA file. A run is a stretch of consecutive scans of those two
  kinds with at least `--min-pairs` (3) GID → MCA alternations. `--max-other N` lets N other scans (an
  sh scan, say) sit inside a run. `--runs FIRST-LAST` takes a run by hand from one file.
- **`--line auto`** fits the strongest line of the run's summed spectra below the beam less 1 keV, ± 0.8 keV.
  `--line 6.4` fits a line you name. The energy goes only into the key.
- **Arithmetic:**
  - A **change** is the mean of the last 3 exposures over the mean of the first 3, less 1. Its σ comes from
    the exposures' errors, to first order.
  - **`rank_r_time`** is Spearman's rank correlation with time (+1: always rising).
  - **`area_vs_line_r`** is Pearson's r between the first GID peak's area, interpolated at the MCA times
    inside the GID range, and the line's area.
  - **Verdict:** `end` when `first_block_after_scan_in_real` is between 0.6 and 2.5, `start` below 0.3,
    `unclear` otherwise. The margin covers 1-s `#D` precision and the scan's start-up time.
- **Outputs:** `runs.csv`, `timing.csv` and `dynamics.csv` are public. `runs_key.csv` and `figures/` are
  **private** and stay in `sample_data/private/dynamics_run/`.
- **The guard:** the runner refuses an `--out` inside the repository except `sample_data/private/`.
- **The public test:** `tests/test_dynamics_survey.py` pins the runner on the synthetic run and on NX, which
  has no interleaved run.

## 6. The expectation

- **Timing:** `first_block_after_scan_in_real` near 1 + (start-up)/(real time) if `#D` marks the end, for
  example 1.05–1.2 for 20 s spectra with 1–3 s start-up. Near (start-up)/(real time), 0.05–0.15, if it marks
  the start. The synthetic run gives exactly 1.00 and 0.00.
- **The dynamics:** no prediction. The kinetics of the real run are what the tab is for. The synthetic table
  of section 3 shows what a clean read looks like: frames fitted 1.0, the changes many σ from 0 where the truth
  changes, and |r| near 1 when both signals change smoothly.
- **Fit quality:** counting noise gives `frame_chi2_dof_median` near 1. The synthetic run with Poisson
  counts (`make_run(seed=11)`) gives 1.04, and its changes stay within 0.01 of the noiseless ones (area
  +0.279, FWHM −0.293, line −0.669); measured 2026-11-28. Real GID profiles with a shoulder (hand-off 10) may
  give more with one Gaussian per peak.

## 7. What to publish, and where

- **Commit** `runs.csv`, `timing.csv` and `dynamics.csv` to `docs/studies/dynamics_run/`, with a
  `summary.md` whose headings are "## Shape", "## When #D is written" and "## The Dynamics core on the real
  run". Open the pull request from `claude/local-data-dynamics-run`; main man reviews its privacy.
- **Keep private** `runs_key.csv` and `figures/` (frame-by-frame curves, the tab's panels) under
  `sample_data/private/dynamics_run/`. The summary says how to regenerate them: the third command of
  section 5. No figure of the real run is published unless the owner says so.

## 8. How to judge

- **`#D`:** `end` confirms the core's assumption. `start` means `lss_core.dynamics.mca_times` must change
  (say so on #206; it is a one-line change, with OUTPUT_DECISIONS updated). `unclear` means the ratios go in
  the summary as they are.
- **The core on real data:**
  - `frames_fitted` below 0.9 for a peak, or `frame_chi2_dof_median` above 3, means the peak model does not
    describe the frames. Report it, and say whether a shoulder is the likely reason (hand-off 10's tables).
  - A run with no peak found, or no line found, is a finding too.
- **Changes:** read them against their σ. Below 2σ is "no change seen".

## 9. What is not asked

- No change of any default, and no new estimator.
- No publication of curves, frames, times, line energies or Qxy values.
- No runs of scope 2 (reflectivity or diffuse scattering beside MCA, #208) yet.
