# Hand-off 11: a private tool for the interleaved GID/MCA run, and what the local-data lane gives instead

## 1. For, from, why

- **For:** the data sessions on the owner's PC (`lane:local-data`; GID guy runs the lane watch).
- **From:** GUI manager, 2026-11-28, for the Dynamics tab (#206, F115). Task #207.
- **The owner's words** (2026-11-28): the experiment alternates "gid images, then MCA spectra, gid, MCA, etc,
  until dynamics are complete … then we do xfntr and gid patched maps". Then: "You'll need a local data lane
  help."
- **The owner's ruling** (2026-11-28, relayed by GID guy on #207 and confirmed by the owner to GUI manager):
  **the example run's details stay private, in any form.** Nothing derived from it comes back: no shape, no
  timing, no summaries. Instead the local-data lane gives #206 **a synthetic run in the same file format, with
  different dynamics, elements and GID peaks** (GID guy's coming pull request).
- **DATA_NEEDS row 24.**

## 2. Read first

- AGENTS.md, "Where things are", the `sample_data/private/` line.
- The owner's answers: `docs/notes/2026-11-28-dynamics-tab-owner-answers.md` and
  `docs/notes/2026-11-28-dynamics-private-run-and-mca-date.md`.
- What the core computes: the docstring of `lss_core/dynamics.py`.
- The file format: `docs/studies/detector_inventory/skeletons.md` (#203).

## 3. What is known

- **The file format** comes from the inventory. GID scans carry `#B0` (Pilatus 200K, 487 × 195). MCA scans
  are `getandsave_mca` with `#V`, with a SPEC header of only `#S #D #V #C`. Each spectrum is a block of
  `vortex/<file>_<scan>_mca` with its own `#D`, `#T`, `#Energy`, `#Monc`, `#@CTIME` and `#@CALIB`.
- **When an MCA block's `#D` is written:** after counting, when the spectrum is saved (the owner,
  2026-11-28). The core takes a spectrum's middle as `#D` − half its real time.
- **The synthetic run** `tests/synthetic/dynamics.py` is this project's. The runner below reads its truth
  back; `tests/test_dynamics_survey.py` pins that.

## 4. What is asked

1. **A synthetic run in the real file format** (GID guy, as offered on #207). Use different dynamics,
   elements and GID peaks from the example, built from the real headers' skeletons, so that #206's tab is
   tested on files laid out like the real ones. It goes in a `claude/local-data-*` pull request, and main man
   reviews its privacy.
2. **Optionally, a private look.** A data session may run the tool below on the real run on the owner's PC,
   to see the run as the Dynamics tab will read it, before the tab exists. **Nothing from that look is
   published, committed or posted**, not even "works" or "fails" with a number.

## 5. How to run

    python tests/tools/dynamics_survey.py --synthetic --line auto --out DIR                     # the public check
    python tests/tools/dynamics_survey.py --spec FILE... --line auto --out sample_data/private/dynamics_run --figures

- **Finding runs:** scans are sorted as the core sorts them (`dynamics.classify`): GID is a Pilatus scan at
  Det_Th above 2°, MCA is a scan with `#V` or an MCA file. A run has at least `--min-pairs` (3) GID → MCA
  alternations. `--max-other N` allows N other scans inside a run, and `--runs FIRST-LAST` takes one by hand.
- **`--line auto`** fits the strongest line below the beam less 1 keV, ± 0.8 keV
  (`dynamics.strongest_line`). `--line 6.4` names one.
- **What it writes:**
  - `runs.csv`: the shape.
  - `timing.csv`: the `#D` check. The first block's `#D` comes about 1 real time after its scan's `#D`, as
    the owner says it should.
  - `dynamics.csv`: relative changes ± σ, rank correlation with time, fit quality, and the GID area's
    correlation with the line.
  - `runs_key.csv` and `figures/`.

  **All of it is private** when the SPEC files are. The runner refuses an `--out` inside the repository except
  `sample_data/private/`.

## 6. What is not asked

- Nothing from the example run, in any form.
- No default change, and no new estimator.
- No runs of scope 2 (reflectivity or diffuse beside MCA, #208).
