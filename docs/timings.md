# Timings

Written by `pytest -m bench` (`tests/test_bench_selection.py`).
Local disk, offscreen Qt, x86_64, Python 3.13.18. Single run; expect
run-to-run variation of 10-20 %. Production reads from a
network drive, which these numbers do not include.

"Files" and "MB" count data files opened during the step and
their total size; they do not depend on disk speed.

| Step | Seconds | Files | MB | Note |
|---|---|---|---|---|
| open SPEC file (15 scans) | 0.41 | 2 | 0.1 |  |
| select one scan (27 frames listed) | 0.23 | 0 | 0.0 |  |
| select 1 frame (read + show) | 0.47 | 1 | 0.4 |  |
| select the same frame again | 0.24 | 0 | 0.0 | served from the memory cache |
| select all 27 frames of the scan | 1.04 | 26 | 9.9 | only the first 10 are drawn |
| add the same 27 frames one click at a time, clicks slower than 150 ms | 24.42 | 0 | 0.0 | frames come from the cache; every click redraws the selection |
| the same 27 clicks in quick succession | 1.14 | 0 | 0.0 | merged into one redraw |
| select 4 scans (96 frames listed) | 0.14 | 0 | 0.0 |  |
| select all 96 frames | 1.15 | 69 | 26.3 |  |
| reflectivity patch: integrate 96 frames | 0.23 | 0 | 0.0 |  |
| reflectivity patch: accept 3 overlaps | 0.30 | 0 | 0.0 |  |
| open SPEC file (142 scans) | 0.50 | 2 | 1.4 |  |
| select 6 fluorescence scans (MCA files read) | 0.05 | 6 | 0.1 |  |
| select all 6 spectra | 0.62 | 0 | 0.0 |  |

## Where the time goes: selecting 96 Pilatus 100K frames

Own time by where the code lives, from a profiled repeat of
the step. The profiler slows everything, so only the shares
are meaningful.

| Part | Share |
|---|---|
| matplotlib (layout, text, drawing) | 82 % |
| built-ins and everything else | 13 % |
| numpy and scipy | 5 % |
| image reader (TwoDDetector.py) | 0 % |
| window code (mainwindow.py) | 0 % |

## Where the time goes: selecting 6 MCA spectra

Own time by where the code lives, from a profiled repeat of
the step. The profiler slows everything, so only the shares
are meaningful.

| Part | Share |
|---|---|
| matplotlib (layout, text, drawing) | 77 % |
| numpy and scipy | 15 % |
| built-ins and everything else | 9 % |
| window code (mainwindow.py) | 0 % |

<!-- bench:mca-spectra -->
## The MCA spectra panel (#475)

Written by `pytest -m bench -n0 tests/test_bench_mca_spectra.py`. Synthetic 2048-channel spectra (about 74 % of the channels zero), a 3022 x 600 px view, offscreen Qt, AMD64, Python 3.12.4. Single run.

| Step | Seconds | Note |
|---|---|---|
| 100 spectra: build and paint | 0.30 | 1 px lines, legend collapsed |
| 100 spectra: repaint | 0.03 |  |
| 100 spectra: selection change (other spectra) | 0.17 | pool items reused |
| 100 spectra: log y on | 0.28 |  |
| 100 spectra: zoom | 0.06 |  |
| 100 spectra, matplotlib before #475: replot | 1.30 | 'o-' and a legend entry each |
| 100 spectra, matplotlib before #475: replot, log y | 2.27 |  |
| 1000 spectra: build and paint | 2.81 | 1 px lines, legend collapsed |
| 1000 spectra: repaint | 0.20 |  |
| 1000 spectra: selection change (other spectra) | 1.90 | pool items reused |
| 1000 spectra: log y on | 2.81 |  |
| 1000 spectra: zoom | 0.48 |  |
| 1000 spectra, matplotlib before #475: replot | 13.86 | 'o-' and a legend entry each |
| 1000 spectra, matplotlib before #475: replot, log y | 16.06 |  |
<!-- /bench:mca-spectra -->

<!-- bench:timeline -->
## The timeline tab at thousands of scans (#477)

Written by `pytest -m bench -n0 tests/test_bench_timeline.py`. NX school's 15 scans repeated (public data), the real window at its least height, offscreen Qt (304 font families: with none, no label is drawn), AMD64, Python 3.12.4. Seconds; one run, except "one scan more": median (range) of 3 runs. "Longest freeze": the longest time the window handled no event. The freeze varies with where Python's full garbage collection falls (about 0.04 s: measured 0.057-0.080 s with it disabled, 0.104-0.142 s with it). The aims are #477's, at 3,000 scans.

| Step | 300 scans | 3,000 scans | Aim at 3,000 |
|---|---|---|---|
| the tab shown: the file read and drawn (s; longest freeze) | 0.362; 0.065 | 3.418; 0.328 |  |
| the view drawn again from nothing | 0.031 | 0.295 |  |
| a paint at Fit all | 0.005 | 0.019 |  |
| one scan more: the timeline's update (s; longest freeze; items made) | 0.042 (0.041-0.043); 0.026 (0.021-0.029); 5 | 0.398 (0.383-0.417); 0.066 (0.063-0.104); 5 | freeze < 0.1 |
| one scan more: the whole live tick (s; longest freeze) | 0.050 (0.048-0.052); 0.035 (0.035-0.036) | 0.468 (0.461-0.478); 0.084 (0.082-0.087) | freeze < 0.1 |
| a zoom step in from Fit all, painted (worst of 5) | 0.006 | 0.025 | < 0.05 |
| a mouse move over the lanes (average; worst of 60) | 0.000; 0.006 | 0.001; 0.001 | < 0.05 |
| the Environment lane on (Monc); off (each: s; longest freeze) | 0.026; 0.026; 0.008; 0.008 | 0.211; 0.144; 0.034; 0.034 |  |
| the window 80 px taller: the lanes grow | 0.019 | 0.108 |  |
<!-- /bench:timeline -->
