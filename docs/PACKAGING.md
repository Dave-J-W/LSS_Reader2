# Packaged builds (F46)

Users get a folder (Windows) or an app (macOS) with Python and every
library inside; nothing to install.

## Making a build

On GitHub: Actions tab → **build** → *Run workflow* (or push a tag
`v1.2`). Windows and macOS are built on GitHub's machines, each build runs
its self-test on the NX school data, and the results are kept as
artifacts `LSS_Reader-Windows` and `LSS_Reader-macOS` (zip files on the
run's page). Ordinary pushes do not start it.

On your own machine (same platform as the build you want):

    pip install -r packaging/requirements-build.txt
    pyinstaller --noconfirm packaging/lss_reader.spec
    dist/LSS_Reader/LSS_Reader --self-test sample_data/NX_school/2026sep/20260923 tests/reference/legacy_export/nx_scans_6-9

## What is in it

- `packaging/lss_reader.spec`: every `.ui` file and the four icons; the
  custom widget module the `.ui` files import (`mplwidget`; `mpl2dwidget`
  went in #465 plan 2). No machine-specific paths.
- `packaging/requirements-build.txt`: library versions pinned to the
  ones the test suite passed with. Change them only with a full test run.
- `LSS_Reader --self-test SPEC PREFIX`: opens the window (so the `.ui`
  files and icons are found inside the build), reduces scans 6–9 with
  the legacy patch (the reference files are the legacy reduction, rule 3) and
  compares `_ref.txt`/`_rrf.txt` with `PREFIX_ref.txt`/`_rrf.txt` byte for
  byte; since 2026-11-27 (#148) it also writes the same curve as `.ort` and reads it back with orsopy
  ("ORSO: written and read back"), so a build without orsopy fails. Since 2026-11-29 the build also carries
  PyMca5 (the owner's "PyMca beside" option, `lss_core.xrf_pymca`) with its data tables
  (`collect_data_files`); a build still to be checked: the option should say whether PyMca imports. Exit code 0 when all hold. `$LSS_SELFTEST_REPORT` also writes
  the report to a file (a Windows build has no console).
- **The Tools collection** (owner, 2026-12-02: the demonstrators work in the built reader without choosing a
  folder, on the sample data shipped with it). `lss_toolbox/bundle.py` lists what the build carries:
  - the scripts of every item the packaged build offers (`lss_toolbox.sources.offered`: not the checks of the
    repository, not the figures made elsewhere, not the items that need the owner's private data), with the
    generators they import from `tests/` (`tests/synthetic`, `tests/demonstrator`, `tests/synth.py`), as
    source at their repository paths;
  - the sample data, `sample_data/NX_school` and `sample_data/pilatus1m_released` (about 110 MB), and the
    committed tables the items declare they read (`Tool.inputs`: the public MCA blanks, the study tables);
  - the modules they import that the window does not (hidden imports): `lss_core`, `fitbench`, SciPy's
    and matplotlib's submodules. Optional engines not installed where the build is made (Sherpa, Larch,
    scikit-beam) are left out; their items fail with an import error.
  - The program runs a tool through itself: `LSS_Reader --run-tool tests/tools/<script>.py <args>`
    (`lss_toolbox.runtool`; `multiprocessing.freeze_support()` first, so that a tool's worker processes
    start on Windows and macOS). The self-test runs two: `monitor_witness` on the shipped sample, and
    `mca_fit_demo` on synthetic data with two worker processes ("Tools: … ran").
  - The program's own worker processes (#424, `lss_core.procpool`): the window's process starts them from
    itself, and `freeze_support()` runs before Qt is imported, so a worker never loads Qt. The self-test starts
    two and fits NX scan 14's burn on them and in the loop ("Worker processes: … identical to the loop").
  - Docs buttons open the document's page in the public repository (the build carries no documents).

## Measured

- **2026-12-02, Windows, the owner's PC (main man), the build workflow's Windows artifact** (run 46987264844,
  `main` at 993c649; 157 MB zipped, 451 MB unpacked):
  - The self-test passed on GitHub's runner and again on the PC (window with 12 tabs, `_ref.txt` and
    `_rrf.txt` identical, ORSO read back, both Tools runs).
  - **A tool's output streams through the windowed build:** a script printing a line a second, run as
    `LSS_Reader.exe --run-tool` with its output read through a pipe (as the Tools window's QProcess does),
    delivered each line 1.00 s after the last, stderr too. Worker processes started by spawn work
    (`mca_fit_demo.py --workers 2`, exit 0, its figure written).
  - **Two Windows bugs found and fixed:** (1) the child wrote its output in the ANSI code page (cp1252: ± as
    `\xb1`), which the window and `output.txt` read as UTF-8, so ± and µ showed as '�' or broke the read;
    the run's environment now sets `PYTHONIOENCODING=utf-8` and `runtool.streams()` switches an existing
    stdout to UTF-8. (2) A chosen SPEC file reached a one-value option wrapped in quotes (`shlex.quote`
    quotes every Windows path), so the script couldn't open it; now passed as it is. Tests in
    `test_toolbox_package.py`. The build measured here predates both fixes.
  - Not done: clicking through the Tools window by hand (the pipe test above covers what it reads).
- **2026-12-02, Linux, this container, with the Tools collection (#383):**
  - Size: 676 MB unpacked; `main` at 04b4a1d built the same way gives 544 MB. The 132 MB more are the sample
    data (106 MB), the tables and tools (9 MB), and libraries only tools import (xraylib).
  - The self-test of the built program passed: window with 12 tabs, `_ref.txt` and `_rrf.txt` identical,
    ORSO read back, and both Tools runs ("Tools: monitor_witness.py ran", "Tools: mca_fit_demo.py ran").
  - Windows and macOS not yet built: the next run of the build workflow checks them.
- **2026-11-18, Linux, this container:** a build from this recipe (PyInstaller 6.22.3, Python 3.13), 464 MB
  unpacked; its self-test passed from the repository and from another folder.
- **2026-11-26, Linux, again** (the code of `main` at d69f054, for the release): 466 MB; the self-test passed
  from another folder (window with 9 tabs; `_ref.txt` and `_rrf.txt` identical).
- **2026-11-26, GitHub, the workflow started by hand on `main` at d69f054** (run 45751301360, 4 min): **both
  built and passed their self-test.** On Windows: the window opened with 9 tabs, and `_ref.txt` and `_rrf.txt`
  were identical to the reference. Downloads: `LSS_Reader-Windows` 129 MB and `LSS_Reader-macOS` 292 MB
  (zipped), kept until 2027-02-24. The sample-data download is added from the next run on. Not yet done:
  the clean-PC test below (a person on a Windows PC without Python).
- **2026-11-26, the build to ship** (main at ce38cf4, run 45879045324, at main man's request: after F110,
  the open-time lock, the crash and export fixes, the export rule and F112): **Windows built and passed its
  self-test** (window with 9 tabs, `_ref.txt` and `_rrf.txt` identical); downloads `LSS_Reader-Windows`
  129 MB and `LSS_Reader-sample-data` (304 files). macOS: GitHub had no macOS runner free for 15 min
  ("not acquired by Runner"); re-run, it **built and passed its self-test too** (`LSS_Reader-macOS`
  292 MB). The clean-PC test should use the next run's download (it adds #132 and #135).
- **2026-11-27, the build for the tag** (main at cc599e4, run 45918527279, started by main man at the owner's
  request while tools man was busy): after #132 (index numbers) and #135 (Plot options takes the Customize
  editor). Windows and macOS built and passed the self-test: window with 9 tabs, `_ref.txt` and `_rrf.txt`
  identical. Downloads kept to 2027-02-25.
- **2026-11-27, released:** the owner tagged `v2.0.0` (on 01ae585, which has the same code as cc599e4; only
  two docs differ) and published the GitHub release "Reader 2". The tag's build, run 45919642733, passed.
  **The builds are attached to the release** (project manager, at the owner's request, 2026-11-27). These
  are `LSS_Reader-2.0.0-Windows.zip`, `-macOS.zip`, `-sample-data.zip` and `SHA256SUMS.txt`. They don't
  expire. They are that run's artifacts, with every file byte-identical and the Unix permissions kept
  (the macOS binary is 755). Each is wrapped in a named top folder, so it unpacks as `LSS_Reader\`
  (Windows) or `LSS_Reader.app` (macOS) instead of loose `_internal\` or `Contents/` folders.
- **2026-12-05, released 2.1.0** (main man; owner: "Start a build on the current repo state and call it
  2.1"): `v2.1.0` on 4b9d812b, release "Reader 2.1". Before the tag: the quick suite (47578444663) and the
  nightly with "release" ticked (47578452533: release, slow, sweep, fitbench). The tag's build, 47580397950,
  passed on both systems. Its assets are wrapped as for 2.0.0 (the entries' bytes, CRCs and mode bits checked
  against the artifacts).
- **2026-12-05, released 2.1.1** (owner: "fixes only"): `v2.1.1` on 5f947927, branch `release-2.1`. That is
  `v2.1.0` with #470 and #467 cherry-picked, the privacy audit's forward fixes, and the burn images made on
  the runner (#474). The quick suite (47596728178) and the release nightly (47596730122) were started by hand on
  the branch. The tag's build, 47604451813, passed, and its assets are wrapped as above. The branch is the
  owner's exception to "no other branches" (AGENTS.md), for patch releases cut from a tag.
  **The release check met an environment change** between the two releases: the runner moved from numpy
  2.5.3 to 2.5.5, Pillow 12.3 to 13.0 and AVX512_SPR to AVX512_ICL, so 13 antialiased pixels of one burn
  image moved. The figures workflow classified it as environment only, and its pull request (#474) carried
  the runner's images.
- **Near-clean test, the owner's PC** (project manager, 2026-11-26, run 45751301360's Windows build): Python
  off PATH, every `PYTHON*`, `CONDA*` and `QT_*` variable unset. The self-test passed in 9 s, and a plain
  start showed the window in 4 s and closed cleanly. Not a truly clean PC: Python and the Visual C++
  runtimes are installed there.

## Clean-PC test (a check on the released 2.0; it no longer blocks anything)

Not yet done by anyone. **Not in Windows Sandbox on the owner's PC** (it froze that PC, 2026-11-26).
Use the `v2.0.0` build (run 45919642733).

Done by a person on a Windows PC that has never had Python or the reader on it: a beamline PC or a
spare laptop. **Do not use Windows Sandbox on the owner's PC** (project manager, 2026-11-26/27: enabling and
running it there was followed by an unexpected shutdown, then a hard freeze that left half-written files as
zeros and a startup disk the PC could not find until the owner repaired it; no test result came out;
`docs/RELEASE_PLAN.md`, blocker 4).

1. **Download** both zip files from the build run's page (Actions → build → the run → Artifacts):
   `LSS_Reader-Windows` (the program) and `LSS_Reader-sample-data` (the NX school data and the reference
   files). Unzip both into one folder, say `C:\LSS`.
2. **Start it:** double-click `C:\LSS\LSS_Reader\LSS_Reader.exe`. The window should open within about
   30 s, with no console and no error. Help → About shows the version.
3. **The self-test,** in a Command Prompt:

       set LSS_SELFTEST_REPORT=C:\LSS\selftest.txt
       C:\LSS\LSS_Reader\LSS_Reader.exe --self-test C:\LSS\sample_data\NX_school\2026sep\20260923 C:\LSS\tests\reference\legacy_export\nx_scans_6-9
       type C:\LSS\selftest.txt

   The last lines should read `_ref.txt: identical`, `_rrf.txt: identical`, `self-test passed`.
4. **By hand,** following `docs/manual/quick_start.md`:
   - File → Open Spec File: `C:\LSS\sample_data\NX_school\2026sep\20260923`;
   - choose the series of scans 6–9, tick Select All, then Pilatus → Ref Patch, and Next>> three times;
   - Reflectivity → Export, to the Desktop. Two files appear: `<name>_ref.txt` and `<name>_rrf.txt`.
5. **XModFit** (on the owner's machine) reads the `_ref.txt`.
6. **Report on #55:** pass or fail for each step, the Windows version, and anything in the Messages pane
   (View → Messages).

## The owner's testing copy (`packaging/testing_copy/`)

The owner tests on a copy of `main` kept up to date by itself (set up 2026-12-07): a clone, its own venv, and
these two files beside them.
- **`update.ps1`** moves the clone to the newest commit of `main` whose `tests` push run passed, so a red
  build is never installed. It never updates under a running copy, and reinstalls the requirements when they
  changed.
- **`LSS Reader2.vbs`** runs `update.ps1 -Launch` with no console: the desktop and Start-menu shortcuts
  "LSS Reader2 (latest)" point at it. A scheduled task runs `update.ps1` alone at logon and every 2 hours.

**They update themselves** (owner, 2026-12-09: "have the latest version script update itself on launch").
These files in the repository are the master copies. After the clone is updated, a copy here that differs from
the one in use replaces it. A replaced `update.ps1` then runs again at once, so every launch runs the newest
green script. Change them here, never in the installed copy: an edit there is overwritten at the next launch.

## Open (owner's decisions)

- **macOS signing.** An unsigned app is blocked by Gatekeeper; users can
  right-click → Open the first time, or the app can be signed and
  notarised with an Apple Developer ID (paid account, secrets in GitHub).
- **Size.** Most of the 464 MB is SciPy, SymPy and Qt; SymPy is used only
  in one calculation (`solve`) and could be dropped later.
- **Distribution.** Artifacts expire after 90 days, so each version's builds go on its GitHub Release (done
  for 2.0.0). The artifact zips have no top folder: wrap them as above before attaching, keeping each
  entry's mode bits. Automating this in the workflow is open.
