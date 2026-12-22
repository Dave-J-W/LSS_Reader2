# Testing

Start with `AGENTS.md` in the repository root for the rules; this file is
the reference for how the suite is built and how to add to it.

## Setup

    python -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt

`requirements-dev.txt` includes `pytest-xdist`, which makes the suite run
in parallel (below). A cloud session (claude.ai/code) starts without the
program's libraries: install them first (about 10 s), or put that line in
the environment's setup script so that every new session has them.

No display is needed; the tests run Qt on its `offscreen` platform. Verified
from a fresh clone on 2026-11-14 with Python 3.13, PyQt5 5.15.11,
NumPy 2.5.4, SciPy 1.18.1, Matplotlib 3.11.2, Pillow 13.0.0, lmfit 1.3.4,
sympy 1.14.0, pytest 9.2.0. `requirements.txt` is unpinned; if a newer
library changes a number, record it in `physics_notes.md`.

## Running

Times measured 2026-11-23 on a 4-CPU, 16 GB cloud container, parallel
(the default):

| Command | What | Time |
|---|---|---|
| `pytest` | fast suite: unit tests and GUI workflows on synthetic data | 16.5 min on GitHub's 4-CPU runner (2,849 tests at 7af93a46, 2026-12-08), run by CI as three jobs of about a third each since #511; earlier: ~5 min (1176 tests, 2026-11-24: 6 min 13 s on 4 workers beside another agent's job, 861 s CPU in all, at most 1.6 GB per worker and 4.9 GB together; ~2 min at 761 tests on 2026-11-23; 9 min 44 s in one process before 2026-11-23) |
| `pytest -m slow` | regressions on real data in `sample_data/` | ~4 min (487 tests; ~25 min in one process) |
| `pytest -m private` | the tests on the owner's private data (AGENTS.md rule 16), found by `tests/private_data.py`: `sample_data/bu` and `sample_data/private`, or `$LSS_BU_DIR` and `$LSS_PRIVATE_DIR`. They skip where the data are absent. From any session, `python tools/real_data.py --ref <branch>` in LSS_Reader2-private runs them on the PC runner and prints pytest's summary (#540, #541) | as the data |
| `pytest -m bench -s` | timing table, rewrites `docs/timings.md` (always in one process) | ~30 s |
| `pytest -m sweep` | crash inventory (see below); each state shared by 8 tests (`SWEEP_PARTS`), so more CPUs finish it sooner | ~9 min (194 tests, 2026-11-24, each control in a forked copy of the state window; 21 min 26 s building a window per control, `LSS_SWEEP_FORK=0`; ~3 h in one process before 2026-11-23): start it in the background |
| `LSS_UPDATE_CRASHES=1 pytest -m sweep` | regenerate the crash baselines (always in one process) | longer: one process |
| `LSS_UPDATE_PREFS_DIALOG=1 pytest tests/test_gui_preferences_table.py -n0` | rewrite the Preferences dialog's fingerprint (`tests/reference/preferences_dialog.json`), only for a deliberate change of the dialog (#465 plan 3) | seconds |
| `LSS_UPDATE_REF_TAB=1 pytest tests/test_gui_ref_tab_fingerprint.py -n0` | rewrite the Reflectivity tab's fingerprint (`tests/reference/ref_tab.json`: the tab empty, with frames shown, after Ref Patch with the bootstrap's two stages, with a mask, after a three-scan patch, and the identical-scans window's Merge and Drop, on synthetic data; each user-triggered `ref*` path walked once: Export, Delete, Propose, the Qc menu, Return in a field, the Pilatus tab's Reflectivity button, the close-up drawn when the tab comes forward), only for a deliberate change of the tab; it guards #525's move of the `ref*` methods out of `mainwindow.py` (always in one process) | ~14 s |
| `LSS_SWEEP_TIMES=FILE pytest -m sweep` | also append each control's time (state, control, seconds) to FILE, to find a slow one | |
| `pytest -n0 …` | in this one process (debuggers, `--pdb`) | |

Test windows open at their minimum size (`w.resize(1, 1)` in the `window` fixture and the sweep's `make_window`; 2461 × 693 since the window grew, not `mainwindow.ui`'s 3367 × 1281): every plot is still drawn, on about 40 % of the pixels. Measured 2026-11-24 on three GUI test files, 107 s → 94 s of CPU (the archived commit 69d8585, ported).

`slow`, `bench` and `sweep` are deselected by default (`pyproject.toml`).

**The quick suite's budget (owner, 2026-12-03, #439).** The quick suite stays under about 10 min on GitHub's runner (489 s at a4e6b44a). It checks wiring and the defaults that ship; depth goes to `slow`, which runs nightly. A quick test should take a few seconds. CI prints the slowest 40 test phases over 5 s at the end of the quick job's log (`--durations=40 --durations-min=5`): **a test listed there above 10 s is moved to `slow` or trimmed in its next commit**, unless it guards a default that ships. Such a test keeps one small case in quick and puts its full grid in `slow`. A study's or figure tool's tiny run goes to `slow` and leaves a smoke import in quick. Moving a test to `slow` never weakens it (rule 1): it still runs every night. **CI runs the quick suite as four jobs side by side** (#511, 2026-12-08; four since 2026-12-15): `LSS_SHARD=i/N` (`tests/conftest.py`) keeps the i-th of N parts, so a run takes about a quarter of the suite's time; the job `quick` is green when all four are. The budget still counts the whole suite. To rerun one part as CI did: `LSS_SHARD=2/4 pytest`.

**How the parts are split (#673, balancing the parts by measured time, 2026-12-18).** `shard_of` keeps each test module whole in one part, so its fixtures are built in that part only, and fills the parts longest first from each module's measured time in `tests/quick_durations.json`: each module goes to the part with the least time so far. A module missing from the file (a new one) gets the median module time; equal times go in name order, so every run and every worker gets the same split. The quick job uploads each part's junit file as the artifact `quick-junit-1` .. `quick-junit-4` (kept 14 days). To refresh the times from CI's own runners, download a green run's four files and run the tool. It rescales each file to the current table, which divides out that part's runner (their speeds differ by up to 2x within one run), then takes each module's median over the files it is in. Give several runs' files, since one run's slow runner is otherwise the table:

    gh run download <run id> -p "quick-junit-*" -D junit
    python tests/tools/quick_durations.py junit

and commit the new `tests/quick_durations.json`. `tests/test_test_infrastructure.py` fails when the file names fewer than 90 % of the test modules; rerun the tool then. The measurement behind the change: `docs/notes/2026-12-18-quick-split-by-time.md`.

`pytest -m release` (before a release, on GitHub: the nightly workflow started by hand with "release" ticked) also compares committed figures pixel for pixel on GitHub's runner. Those figures must be made there: the workflow **figures on the runner** (`.github/workflows/figures-on-runner.yml`, started by hand with the Tools items) audits them in the release job's environment, running the products' own commit beside today's code, and keeps what it made as an artifact. Only where its report says 'environment' (or a revision stamp) are the runner's images taken: with "open a pull request" ticked (the default; owner, 2026-12-01) the workflow commits those images, and nothing else, on `claude/figures-on-runner`, opens or updates a pull request into main and starts the quick suite on it (#309).

**Parallel by default (2026-11-23).** With `pytest-xdist` installed, a
plain `pytest` starts one worker per CPU this process may use, at most one
per 2 GB of available memory (`conftest.pytest_xdist_auto_num_workers`),
and hands tests out by work stealing. `-n N` chooses; `-n0` runs in one
process. These stay in one process by themselves: `-m bench` (timings) and
`LSS_UPDATE_CRASHES` / `LSS_UPDATE_GOLDEN` (they rewrite shared files).
Without `pytest-xdist` everything runs in one process, as before. There is
no need to shard by hand, to run suites in the background, or to clean up
after a run.

**What this asks of a test.** Workers are separate processes, and tests
run in any order: write only under `tmp_path` (never fixed names in the
temporary folder, the repository or `sample_data/`), and do not rely on
state another test left behind.

**Threads and timing (2026-12-03, #398).**
- In a GUI test, the `recorder` fixture makes `time.sleep` do nothing. To make a worker or a test wait, use
  `threading.Event().wait(seconds)`.
- A result computed on threads must not depend on how many: compare `workers=1` with several, bit for bit, NaN
  equal (invariant I47).
- A GUI test that fails only on GitHub's runner may be a race. Run it here with every CPU busy: a few
  `python -c "while True: pass"` processes for the length of the run. That reproduced `test_gui_live.py`'s remake
  failures in 3 runs of 6.
- `tests/tools/bench_compare.py` times two checkouts against each other, case by case.
- Where the private data are present (the owner's PC, or a container that has them), `-m slow` also runs the tests
  that read them; on GitHub they skip (#403). They are marked `private` as well, so `-m private` runs them alone,
  and a new one is marked the same way (rule 16; `tests/test_test_infrastructure.py` checks the marking).

**Memory and disk (2026-11-23).** After every test that used Qt,
`conftest.free_windows` deletes every window and dialog still open, closes
pyplot figures and collects garbage: before, every window of every test
stayed alive (a quick run held about 10 GB). A passing test's `tmp_path`
is removed when it ends; failing tests' folders are kept from the latest
run only (`tmp_path_retention_policy`). The image cache is capped at
512 MB per test process. Nothing is left in the temporary folder after a
run (before: 1.2 GB and 121 folders per quick run).
Tests on `sample_data/bu` skip themselves when that private folder is
absent, so a fresh clone passes without it.

## A second, older environment

The suite also runs under Python 3.11 with SciPy 1.13.1 and NumPy 1.26.4
(`pip install "numpy<2" "scipy<1.14" "matplotlib<3.9" "pillow<11" PyQt5
lmfit sympy pytest`). There the GID patching test passes for real, and the
only failures are the two library effects (`interp2d` present, NumPy 1
integer formatting). Use it to produce "legacy" numbers for anything that
cannot run on a current SciPy.

## Files

| File | Purpose |
|---|---|
| `conftest.py` | Fixtures (below). Sets offscreen Qt and the working directory. |
| `synth.py` | Writes synthetic SPEC, Pilatus TIFF and MCA files (outputs must not change; new generators go in `synthetic/`, see `docs/SYNTHETIC_DATA.md`). |
| `sweep.py` | Drives the window: application states, control enumeration, the fork driver (a forked copy of the state window per control) and the fresh-window driver, random walks, `dispose`. |
| `test_walk_crashes.py` | Three crashes the sweep's random walks reached (2026-11-23), each fixed: the Ref Patch close-up with vertical background, SpecPlot's log scale with nothing positive, an empty typed Pilatus distance. |
| `test_test_infrastructure.py` | The suite's own machinery: windows really freed, nothing left on disk, the parallel defaults. |
| `test_plot_speed.py`, `test_mcafiles.py`, `test_gid_redraw.py` | Plots drawn fast and the same (MCA error bars as one path, `pcolor` maps as one mesh); MCA files parsed once per file version; the GID map regridded to Q once per map, not on every redraw (2026-11-23). |
| `test_mca_count_spectra.py` | An MCA file's spectra counted at the byte level give the old line-by-line count to the bit (#828): its edge cases, random files, every generated MCA file and the public sample files, read whole and in blocks, with named cases on a block's edge and a read that fails midway. |
| `test_gui_mca_count_job.py` | The MCA spectra count off the window's thread at opening (#828 (b)): until the job lands the counts are unknown (None), the stale check neither marks nor clears from them and a live tick sees no growth from them; landed, `scanPoints` equals the synchronous count to the bit (in a thread and in a worker process); a job of a file no longer open never lands; a file that grows while the job runs ends with its new count and, with Live on, is seen to grow, also when it grew before the job read it; the landing never runs inside a wait for a task; the save and remakeStale wait for the counts through the window's usual wait, and so does the automatic save at the close; Cancel on a save's wait (the automatic save at the close too) or on remakeStale's, called directly, counts on the window's thread only the files of the series it saves and keeps the job, whose landing then gives every scan the synchronous count, a tick meanwhile (Live off and on) keeping the counts made there; Live on, such a count is against the SPEC points when the job started, so a point gained meanwhile is seen to grow; the landing keeps the window's newer entry of a file that grew after the job read it; the fallback for a caller naming no scans counts every file as before (m04a d2); counts left unknown with no job are counted by the next caller; the landing is a heartbeat section; the opening's turn counts nothing on the window's thread. |
| `test_fresnel.py`, `test_twod_detector.py`, `test_parsers.py`, `test_stitching.py`, `test_gid_area.py` | Unit tests of the numerics, including the analytic invariants in `physics_notes.md`. |
| `test_gui_workflows.py`, `test_gui_cuts.py` | Reduce the synthetic data set through the real widgets and compare with the curve it was generated from. |
| `test_real_nx_school.py`, `reference/` | Real NX school data: SPEC inventory, reflectivity scans 6–9 and GID scan 11 against stored curves produced by this program. |
| `test_ref_export_golden.py`, `legacy_golden.py`, `test_legacy_golden.py`, `reference/legacy_export/` | Today's `_ref.txt` / `_rrf.txt` to 0.18 ppm before printing, against `full/` (rule 3, owner 2026-12-03; a warning above 1 ppb, `allowances.json` for a granted case), and the printed file to its last digit (synthetic and real), the "legacy" fixtures required by the xmodfit hand-off; plus the export format and traps T3, T8. |
| `test_xfntr.py`, `reference/private_hashes.json` | Fluorescence (XFNTR) reduction on synthetic spectra with known line counts: window sum, peak fit, "Fit All"; `_flu.txt` bytes; a SHA-256 of the real `bu` export (private data: only the hash is committed). |
| `test_burn.py` | Burn tests (Legacy tab): synthetic reflectivity frames with a known decay constant; real GID burn (NX school scan 14) against stored curves. |
| `test_trends.py` | `lss_core.trends`: constant, drift, exponential, double exponential recovered; QAICc; errors from the scatter; coverage of the confident 5 % time (slow). |
| `test_burn_trends.py` | `lss_core.burn` / `Experiment.burn`: time axes, synthetic reflectivity τ, synthetic GID profiles per estimator, NX scans 14 and 15 (slow). |
| `test_gui_burn_trends.py` | The burn dialog's Trends tab: opens analysed, options kept, Save to the workbook; GID: one panel per quantity with a right axis in percent, the summary beside them (slow). |
| `test_real_bu.py` | Private data: every scan of every SPEC file opens without raising. |
| `test_known_defects.py` | Defects from `ASSESSMENT.md`, each a strict expected failure. |
| `test_gui_sweep.py`, `known_crashes.json`, `known_crash_sites.json` | Crash inventory. |
| `tools/monitor_noise_mc.py` | Not a test: Monte Carlo behind `docs/reports/monitor_noise.md`. Run with `python3 tests/tools/monitor_noise_mc.py`. |
| `tools/monitor_ratio.py`, `tools/spec_epoch.py` | Not tests: analyses of the sample SPEC files behind entries in `physics_notes.md` (beam variation vs monitor noise; what the Epoch column measures). |
| `test_bench_selection.py` | Timing and file-read counts per user action. |
| `test_progress.py`, `test_prefetch.py`, `test_fit_speed.py`, `test_gid_speed.py`, `test_gui_status_progress.py`, `test_synthetic_beamtime.py`, `test_synthetic_gid_pinhole.py` | #398, threads and progress:<br>- `lss_core.progress`: order, the first error, stages, cancelling, background tasks;<br>- frames read ahead: each once, the same arrays, a slow first read alone not taken for a network drive, Abort;<br>- the faster fits and GID patch: the same numbers bit for bit with any number of workers (I47);<br>- the status bar: percent, Cancel, no events handled inside the window's loops, a fixed place, Fit lines in the background;<br>- the synthetic beamtime and the GID pinhole sets. |
| `test_prefetch_bench.py`, `test_bench_beamtime.py` | `-m bench`, print only (#398): frame reading one by one vs concurrent (`images.prefetch`) at a simulated network latency (`LSS_PREFETCH_LATENCY`, 0.02 s a file); every call of a synthetic beamtime, cold and warm (`LSS_BENCH_SIZE` small / medium / large, `LSS_BENCH_ONLY`). |

Not listed above until 2026-11-22, by area:

| Files | Purpose |
|---|---|
| `test_reader_log.py`, `test_guards_2dplot.py`, `test_guards_reflectivity.py`, `test_guards_remaining.py`, `test_graceful_opening.py` | Stages 0–1: nothing closes the program (real subprocess), every handler guarded before data are loaded, odd SPEC files and folders open quietly. |
| `test_lss_core.py`, `test_api.py`, `test_cut_script.py`, `test_gid_script.py`, `test_script_console.py` | Stage 2: the GUI-free core and scripting; scripted reflectivity, cuts and GID maps write the window's files byte for byte; the Script pane's Python reproduces them. |
| `test_error_budget.py`, `test_gui_error_budget.py`, `test_monitor_gain.py`, `test_per_photon.py`, `test_flux.py` | Errors and normalisation: the budget error model, monitor gain, values per incident photon (xray_fluxor hand-off examples). |
| `test_absorbers.py`, `test_absorber_unknown.py`, `test_absorber_steps.py`, `test_handoff_absorber_steps.py`, `test_foil_fit_from_joins.py`, `test_known_ratio_patch.py`, `test_gui_absfac_energy.py`, `test_spec_absorber.py`, `test_fluorescence_absorber.py`, `test_gui_preferences.py` | Absorbers: factor from the energy, calibrated foils, known ratio in Ref Patch, unknown `#A`, settings inherited from the last `#A`, Preferences. |
| `test_mca_channels.py`, `test_mca_merge.py` | Fluorescence: multi-element files and the element selector; MCA Merge with the owner's XFNTR rule. |
| `test_pinhole.py`, `test_gid_worksheet.py`, `test_gid_scan_join.py`, `test_s1_slit_sum.py`, `test_interp_compat.py` | GID: exact pinhole geometry, responses, joins, distance calibration, the worksheet, joins across 2θ; the S1 slit sum; the interp2d replacement. |
| `test_peaks.py`, `test_gui_peak_fit.py` | Peak module and the cut/MCA fit buttons. |
| `test_timing.py`, `test_series.py`, `test_gui_series.py` | Per-point times; scan series (lines, aborts, guesses: reflectivity, gid, xfntr, energy, burn); the Series list and whole-series selection. |
| `test_workbook.py`, `test_gui_workbook.py` | The per-SPEC workbook: sheets, versions, series ties, stale flags, map grids, automatic saving, notes. |
| `test_patching.py` | Joint-fit reflectivity patching and `lss_core.uncertainty`: P1 removed on the staggered grid, exact quartic data, scaling rules, sensitivities, chain covariance, global = chain, prior combination and guard, stitched covariance, Monte Carlo pulls (slow), NX 6–9 (slow). |
| `test_live.py`, `test_gui_live.py` | Live updates: recipes parsed not executed, point selections carried over, remakes in a worker thread, open displays redrawn, new images and spectra picked up, no reset. |
| `test_packaging.py` | Packaged builds: the recipe bundles what the program loads; the self-test passes from source. |
| `test_gui_map.py` | The GUI workflow map and control inventory (`docs/gui/`) agree with the window in both directions: every inventory id exists, and every named control of the window is inventoried (runs `tests/tools/gui_map.py --check --window`). A new control fails it until its inventory entry is written. |
| `test_toolbox.py` | The Tools collection (`lss_toolbox`, F84) stays in step with the repository: every script in `tests/tools/` is a catalogue item or a listed helper; every option a documented variation sets exists in its script's own parser (captured in one subprocess); every figure committed under `docs/` belongs to an item, or to a step-card trail in `docs/trails/` (its flowchart, and each figure a card names: a trail's figures record a step and are never remade, #864); `docs/TOOLS.md` is the catalogue's rendering (`python -m lss_toolbox --render`). Also the parser capture (never runs a script past its parser), the import graph, staleness from git on a scratch repository, the pixel comparison, run records. |
| `test_toolbox_freshness.py` | Freshness of the Tools collection's committed products (2026-11-25): a fingerprint counts code, not docstrings or comments; the trace records the modules a run imported and the files it read; on a scratch repository, git history ignores prose-only changes, and the verified record calls products current until something the rerun used changes (and stops applying once the products change); what the audit records; text compared apart from the echoed command and timings, a figure apart from its revision stamp; the run records' environment; volatile patterns that match their products; the committed `lss_toolbox/verified.json` names real items. |
| `test_toolbox_gui.py` | The Tools window and menu on a bare QMainWindow (no MainWindow): every page builds from its script, variations change the command, a text tool and a figure tool run end to end (the burn trends reproduce the committed figures pixel for pixel), a synthetic data set opens in the host, a demonstrator window starts and stops, the comparison finds same/different/new images. |
| `test_toolbox_reader.py` | The reader's one hook (`initToolsMenu`): the Tools menu before Help with every item; the host it passes opens a SPEC file and writes to the Messages pane. |
| `test_synthetic_dataset.py` | `tests/tools/synthetic_dataset.py`: each kind (reflectivity with frames, XFNTR, burn) read back by the scripting API; the P29 fault changes only the monitor. |
| `synthetic/` (package), `test_synthetic_xrr.py`, `test_synthetic_xrr_scans.py`, `test_synthetic_xrr_images.py`, `test_synthetic_gid_levels.py`, `test_synthetic_burn_profiles.py`, `test_synthetic_xfntr.py`, `test_synthetic_growing.py` | Generators with known truth (2026-11-22; `docs/SYNTHETIC_DATA.md`): reflectivity of water, DPPC and films (Fresnel, Parratt, Névot–Croce, Kiessig), reduced scans as measured with true factors and faults, frames that reduce to them exactly, the Ref Patch GUI path against the truth; three-level legacy GID (P36, P37 as strict xfails); GID burn profiles; XFNTR yields and spectra; growing files for live mode. |

Note (2026-11-22): `test_gui_workflows.py::test_rapid_clicks_in_the_image_list_are_drawn_once`
waits 100 ms for a selection timer and has failed three times when the
suite ran beside the crash sweep on a busy machine; it passes alone. Since
2026-11-22 it waits up to 3 s for the one draw and then checks that no
second one follows.

## Fixtures (`conftest.py`)

| Fixture | Gives you |
|---|---|
| `qapp` | The one `QApplication` (session scope); also imports the main window once and freezes the garbage collector's view of everything imported (`gc.freeze`), which makes the collection after each test cheap. |
| `recorder` | Makes modal dialogs and menus return at once (a menu Qt opens itself, such as a button's, is closed as soon as it is shown) and records `messages` (message-box texts), `dialogs`, `menus`, and `exceptions` raised in Qt slots. Controls what file dialogs return: `open_name`, `open_names`, `save_name`, `directory` (empty means "cancelled"). |
| `window` | A fresh `MainWindow` (uses `recorder`), output directory set to `tmp_path`; deleted afterwards with `free_windows`. |
| (automatic) | After any test that used `qapp`: `free_windows(qapp)`. A test that creates windows of its own need not close them. |
| (automatic) | Every test ends with matplotlib's rcParams as it started (`matplotlib.rc_context()`). A figure script in `tests/tools` sets its style for the whole process; run in-process by one test, it turned off the spines of every later plot in that worker (CI, 2026-12-08). Keep a script's `plt.rcParams.update` inside `main()`, never at import. |
| `dataset` | Path of a synthetic SPEC file with `pilatus/` and `vortex/` beside it: scans 1–2 reflectivity (scan 2 through one absorber), 3 fluorescence, 4 a motor scan. |
| `loaded` | `window` with `dataset` opened. |

Helpers in `sweep.py`: `STATES` (named application states, each a function
`(window, app, spec)`), `_select_scans`, `_select_images`, `controls(widget)`
(every named control as a callable), `dispose`. Two states,
`pilatus_two_scans_budget` and `mca_frames_budget`, switch the Errors pane to
the budget error model first, so the sweep covers both error models.

## Three kinds of assertion

- **Invariant**: must hold for the physics to be right (for example R_F = 1
  below Q_c). These never change. Each is listed in `physics_notes.md`.
- **As coded**: freezes what the program computes today so that refactoring
  cannot change numbers unnoticed. Marked "as coded" or "characterisation"
  in the test. Changing one is allowed but must be deliberate and recorded
  in `physics_notes.md` with before and after values.
- **Expected failure** (`xfail(strict=True)`): states the behaviour we want
  and currently do not get. Fixing the defect makes the test pass, which
  pytest reports as a failure until the marker is removed in the same commit.

## Recipes

**A numerical unit test.** Call the function directly with arrays you can
reason about; see `test_twod_detector.py`. Methods of `MainWindow` that do
not touch widgets can be called unbound (`MainWindow.fresnel(None, q, qc)`);
those that do need the `window` fixture (`test_stitching.py`,
`test_gid_area.py`).

**A GUI workflow test.**

    def test_something(loaded, qapp, dataset, recorder):
        sweep.state_pilatus_one_frame(loaded, qapp, dataset)   # get into a state
        loaded.ui.someButton.click()
        qapp.processEvents()
        assert recorder.exceptions == []       # nothing raised in a slot
        assert recorder.messages == []         # no message box, if none is expected
        assert loaded.someResult == pytest.approx(...)

**A check against known truth.** `synth.make_dataset` builds peaks whose
height follows `synth.reflectivity`; compare reduced values with that
(`test_gui_workflows.py`). For reflectivity with a physical curve (water,
DPPC, Kiessig fringes) and known join factors, use `synthetic.xrr_scans`
(reduced rows) and `synthetic.xrr_images` (frames); see
`docs/SYNTHETIC_DATA.md`. To test a new reduction path, add a generator
under `tests/synthetic/` so the expected answer is known analytically,
rather than freezing output.

**A real-data regression.** Open the SPEC file, set
`window.directory = str(tmp_path)`, run the workflow, compare with a file in
`tests/reference/`. State in the docstring that the reference is the
program's own output (see `test_real_nx_school.py`). Mark it `slow`, and
`skipif` the data is absent.

**Pinning a defect.** Write the test for the behaviour you want, confirm
with `pytest --runxfail` that it fails for the reason you think, then add
`xfail(strict=True, reason=...)` naming the defect number in
`ASSESSMENT.md`.

**A benchmark on private data.** Never commit numbers derived from
`sample_data/bu`. Export the file to `tmp_path`, hash it, and compare with
`tests/reference/private_hashes.json` (see `test_xfntr.py`).

**A new application state for the sweep.** Add a `state_<name>` function in
`sweep.py` and to `STATES`, then regenerate the baselines.

**A new detector or file format.** Add a writer to `synth.py` first, with a
round-trip test through the real reader, as `write_pilatus_tif` has.

## Crash inventory

The stated goal is that no sequence of selections and button presses raises.
`tests/sweep.py` measures how far the program is from that, in two ways.

**Single controls** (`test_no_new_crashes`). The main window is put into
each of seven states (nothing loaded; SPEC file loaded; a motor scan, a
Pilatus scan, one frame, two scans with all frames, or MCA frames selected).
Every push button, check box, menu action, combo box, line edit and spin box
is then triggered once, each starting from the window exactly as the state
leaves it. When a control opens a dialog, every control of that dialog is
triggered as well. Each state is run twice: with every file dialog
cancelled, and with every file dialog returning a usable path (keys ending
`+paths`).

How each control gets its own window (2026-11-24, the archived commit
29ade46 of 2026-11-22, ported): the window is built in the state once, and
each control runs in a **forked copy** of it (`sweep._ForkDriver`). The copy
starts with that window as it is (nothing rebuilt), triggers the control
(and the dialog child), reports through a pipe and exits. The two files a
fresh window reads, its output folder and the preferences file, are put
back before each control, so no control sees what another did (more strictly
than before: rebuilt windows shared the preferences file). A copy that dies
or hangs becomes an inventory entry ('Signal11 @ child', 'Timeout @ child',
`LSS_SWEEP_CHILD_TIMEOUT` seconds) instead of ending the run. Before a fork
the driver waits until Qt's thread pool has no threads (its expiry is set to
0 while the sweep runs). `LSS_SWEEP_FORK=0`, and every platform without
fork, build a fresh window per control as before.
`test_every_forked_copy_starts_from_the_state` and
`test_a_child_that_dies_is_an_inventory_entry` (quick suite) and
`test_fork_and_rebuild_trigger_the_same_controls` (in the sweep) check it.

`tests/known_crashes.json` records every control that raises, with the
exception type and the function it came from. The test fails if a control
not in the list raises, and also if a listed control no longer raises, so
the list can only get shorter.

**Sequences** (`test_random_walk_raises_only_at_known_sites`). From three of
the states, 150 randomly chosen controls and list selections are applied one
after another with nothing reset in between, for three fixed seeds. A walk
changes whenever behaviour changes, so its steps cannot be pinned; what is
pinned is the set of places exceptions come from. Sites that only walks
reach are listed in `tests/known_crash_sites.json`. A site in neither file
fails the test.

After fixing crashes, regenerate both files:

    LSS_UPDATE_CRASHES=1 pytest -m sweep

**Inside dialogs** (`tests/test_dialog_workflows.py`). The dialogs behind
"Ref Patch" (identical-scans dialog, patch dialog, beam-position and
bad-pixel information dialogs), "Burn test" and the GID actions (patch,
form-factor dialog, save, GISAXS, cuts) have scripted tests and random
walks: every control of whatever dialogs are open is pressed, typed into
(from a bank of good and bad inputs) or chosen from, 40–60 times in a row,
reopening the dialog when it closes. The walks are marked `sweep`.

Not covered: real mouse interaction with the plots. Bruker images are deliberately not covered: that detector is defunct.
