# 11. Saving, exporting and the workbook

[Contents](README.md) · previous: [Timeline and Compare](10_timeline_compare.md) · next: [Plots](12_plots.md)

The reader keeps results in two ways, and every result has a button for each:

- **Export** writes **text files**, in the formats fitting programs read (XModFit and others). You choose
  the name and the folder.
- **Save** stores the result in the SPEC file's **workbook**, an Excel file, with the settings that made
  it, tied to its scans, as a new version.

Reductions are also saved to the workbook by themselves, so nothing is lost if you forget. The workbook is
the record: a reflectivity Export is written from the result saved there, and **File → Export all...**
writes saved results again later without reducing anything.

## The workbook

`<SPEC file>_reader.xlsx`, beside the SPEC file. It has seven sheets, each with a header row and a filter,
so Excel sorts and filters them by kind, scan, version or time:

| Sheet | What it holds |
|---|---|
| Scans | Every scan of the file: number, kind (reflectivity, gid, xfntr, alignment, burn, …), command, series and its place in it |
| Saved | One row per saved result: id (R0001, …), time, kind, scans, label, version, note, the settings (as text), the program's version, the series it came from, the recipe that remakes it, whether it is out of date, and whether it was saved by a button ('user'), by itself ('auto') or remade in Live mode ('live') |
| Data | The reduced data, one row per point, under the result's id |
| Fits | One row per fitted peak, edge or line: centre, FWHM, height, area, each with its error, χ²/dof, shape |
| Trends | Burn-test trends: one row per quantity and model, with AICc, weight, parameters and the 5 % time |
| Maps | GID maps as grids: an x row, then a value row and an error row per y. Select the value block and add a colour scale to see the map. A Ref Patch's covariance is kept here too |
| Settings | The current settings, the fit preferences, and the masks of dropped points |

The Saved sheet also holds:

- Timeline notes and "new sample?" answers, as results of kind "note".
- A row of kind "export" for each export: which result and version, the formats, the files, the folder and
  the time.

A saved Ref Patch keeps everything its files need: R and R/R_F with the Qc and Qoff, the `.ort` header, and
the patch's covariance. So its files can be written again later without the SPEC file.

Only one reader at a time writes the workbook ([chapter 1](01_window.md#two-readers-on-one-file)). A
second reader on the same file shows a yellow "read-only" light, saves nothing and says so. It still
exports, but the export is not recorded.

### Save

Each **Save** asks for an optional note (Cancel saves nothing); **Shift-click** saves without asking.
**File → Preferences → Saving → Ask for a note on every Save** turns the question off, and then Shift-click
asks. Every Save of the same scans is a new version.

### Automatic saving

Every reduction carried through is saved by itself: a reflectivity patch, a cut and its fit, a GID map or a
GID cut, an MCA sum, line fit or merge, a burn test. No note is asked; the Saved sheet's origin says 'auto'.
A result identical to one already stored is not stored again, so redrawing does not pile up rows. The status
bar says what was saved. **Preferences → Saving → Save every reduction automatically** turns this off.

A value typed into Qc or Qoff on the Reflectivity tab redraws the curve at once; its automatic save follows
1.5 s after the last value typed, so typing several values saves once.

SpecPlot curves are raw data, not a reduction, so they are saved only by Save.

### Reopening a file

Opening a SPEC file applies the settings its workbook recorded at the last save, and one message lists what
changed, old → new:

- the Reflectivity fields (background offset, ROI size, Qc, Qoff, norm factor);
- the typed absorber factor;
- the Monc gain and per-photon mode;
- the error and monitor model;
- the GID parameters and the fit options.

Several of these change output numbers, so read the message. An absorber factor that comes from the energy or
the calibrated foils is not restored, and your global preferences are not rewritten. **Preferences →
Saving → Restore a file's settings when it is opened** turns this off.

### Results that go out of date

Each saved result records its series as it was, and the call that remakes it (its **recipe**). When the
file grows (Update Specfile, or Live):

- results whose series has gained scans, or whose scans have gained points, are marked out of date (the
  Saved sheet's stale column, and a message);
- in Live mode they are also **remade** from their recipe and saved as a new version marked "live"; the old
  one is marked "superseded by R…" ([chapter 1](01_window.md#live-mode)). That covers every kind: patches,
  cuts and their fits, GID maps and their cuts, MCA sums and Fit lines, burn tests and SpecPlot curves.

Live is ticked by itself when a SPEC file opens. Untick it and the next file opens without it, until you
tick it again.

Remakes run in the background, and a remade result that is on show replaces it there. Frames you left out of
a result stay out of its remakes. Results reduced from background-subtracted frames have no recipe; they are
only marked. Nor have Fit lines results made with the Fit setup's Model "per-element" or "fit-lines", or whose
main result is Combined ([chapter 8](08_fluorescence.md#the-main-result-the-sum-or-combined)).

## Export

Most Export dialogs say in their title what they add to the name, for example "the name gets _flu.txt". A
name typed with that ending, or with .txt, is not given it twice. The dialog asks before replacing only the
name you typed, not the endings an export adds. After the reflectivity, GID, cut, MCA spectrum and
fluorescence exports, Messages and the status bar list the files written and any that were replaced.

### Reflectivity Export

**Export** on the Reflectivity tab proposes a name made of the SPEC file's name, the sample and the scans,
and goes to the folder the last Export went to. It always writes `_ref.txt` and `_rrf.txt`; R/RF only chooses
what is plotted. Three boxes beside it add (the first two are on by default):

- **+ covariance:** the sidecars `_ref.cov.json` and `_rrf.cov.json`, for a fitter that can use the
  correlations of the patch. They also carry optional terms a fitter may switch on (the step between scans,
  and for PILATUS3 frames the rate correction's own error), and the Qoff, sQz and normalisation with their
  errors, for a fitter's priors. Untick it for the text files alone.
- **+ ORSO:** `<name>.ort`, the ORSO reflectivity format. Its header records the data source and every
  reduction step; type the data owner's name and affiliation once in **Preferences → ORSO header**. Its columns are
  Qz, R, sR and, where the curve's critical edge gives one, sQz. Where that edge fit is not reliable there is
  no sQz column, and the header says why.
- **+ legacy** (off by default): `<name>_ref_legacy.txt` and `<name>_rrf_legacy.txt`, the Ref Patch on show
  patched again by the legacy method, for regression checks and comparisons with older reductions, not for
  fitting ([chapter 5](05_reflectivity.md#export)). The two main files do not change. The box is kept
  between sessions.

Export first saves the result on show to the workbook (quietly, only if it is not there yet) and writes the
files from that saved result. A reflectivity saved before 2026-12-01 cannot be written as `.ort`.

### Export all

**File → Export all...** writes saved results to files, several at once.

- **Pick** results in the list (the latest version of each, newest first): click picks one, Ctrl-click adds
  or removes one, Shift-click picks a run. **Select all** and **The one on show** are shortcuts.
- **Tick the formats:** `_ref.txt`, `_rrf.txt`, `.ort` and "+ covariance" for a reflectivity, "columns
  (.txt)" for every other kind. A format no picked result has is greyed out. The ticks are remembered.
- The files go to the **extracted_data** folder beside the SPEC file (made when missing), each named
  `<SPEC file>_<sample>_S<scans>` plus the format's ending.
- Messages gets one line per result: the files written, any it replaced, and any format it could not write.
  Nothing is reduced again, and each export is recorded in the workbook.

Caveats: kinds other than reflectivity are written as their saved columns, not yet in the formats of their own
Export buttons. "+ covariance" for a reflectivity saved before 2026-12-02 needs the SPEC file's frames, because
its patch is made again from the recipe.

### Every file the reader writes

| Written by | File | Columns |
|---|---|---|
| Reflectivity → Export | `<name>_ref.txt` | Qz (Å⁻¹), R, σ: normalised so the plateau reads 1 |
| | `<name>_rrf.txt` | Qz + Qoff, R/R_F, σ, at the Qc and Qoff in the fields |
| | `<name>_ref.cov.json`, `<name>_rrf.cov.json` | With + covariance: counting-only errors, scan of origin, the scale factors' covariance, optional terms |
| | `<name>.ort` | With + ORSO: Qz, R, sR, and sQz where the edge gives it; a header of the reduction |
| File → Export all | `extracted_data/<SPEC file>_<sample>_S<scans>…` | as the format ticked |
| GID → Export GID | `_qxy_gid.txt`, `_qz_gid.txt` (or `_dth_gid.txt`, `_beta_gid.txt`) | x, I, σ: the map integrated over the other axis |
| | `_q2d_gid.txt` (or `_agnle2d_gid.txt`) | Qxy, Qz, I, σ (or 2θ, β, I, σ): one map cell per row |
| Line/Area Cuts → Export | `<name>S# n_F# m_cut.txt`, `<name>S# n_sumcut.txt` | x, I, σ |
| MCA → Export Integral | `<name>_flu.txt` | x (frame, Qz or energy), I, σ: Fit lines' main result (the sum's fit or Combined, named in its `#main result:` line) or the window sum |
| | `<name>_sum_flu.txt` | x, I, σ: the sum's fit, where Combined is the main result; its limits, width error and pile-up factors as `_sum_flu_limits.txt`, `_sum_flu_width.txt`, `_sum_flu_pileup.txt` ([chapter 8](08_fluorescence.md#the-main-result-the-sum-or-combined)) |
| | `<name>_flu_xeray.txt` | x, I, σ: XeRay's fit, after Fit lines |
| | `<name>_flu_limits.txt` | each spectrum's 95 % interval, where the sum's line was not used |
| | `<name>_flu_width.txt` | x, I, dI, dI_width, where the line's width was fitted on the sum |
| | `<name>_flu_pileup.txt` | x, the pile-up factor F, its error σ_F and the intensity's error from tau, I·σ_F/F, where the pile-up correction ran |
| | `<name>_flu_pymca.txt` | x, I, σ: PyMca's fit, with PyMca beside on |
| MCA → Export Spectrum | `<name><scan>_<point>_<Qz>_mca.txt` | energy (eV), I, σ |
| SpecPlot → Export | `<name>_<scan>_<x>_<y>[_<monitor>].txt` | x, y, σ |
| Burn test → Export | `<name>_burn.txt` | time (s), the dose when Axis is dose, each quantity and its error |
| | `<name>_burn_trends.txt` | every model: χ²/dof, AICc, weight, parameters, change time |
| Dynamics → Export | `<name>_dynamics.txt` | one row per exposure |
| GISAXS → Export GISAXS | `<name>_gisaxs.txt` | Qxy, Qz, I, σ |
| GIOXS → Export | `<name>_frame<A>-<B>_gio.txt`, `_bg_gio.txt` | Qz, I, σ |
| Plot → Export Gradient | `<name>_der.txt` | x, dy/dx |
| Fit Peak window | `_fit.txt`, `_par.txt` | the fitted curve; the parameters (nan where an error could not be estimated) |

Intensities are per monitor count and corrected for the absorbers ([chapter 2](02_normalisation.md)),
except SpecPlot's export, which writes y as plotted: divided by the source when Normalize by is ticked, raw
counts otherwise, and never corrected for the absorbers.
Some files begin with a `#` line saying how they were made.

## Folders

- The workbook and the per-file log go beside the SPEC file.
- Exports go where you choose. The Reflectivity tab's Export remembers the folder it last wrote to, between
  sessions; if that folder is gone, it uses the SPEC file's folder. File → Export all writes into
  `extracted_data` beside the SPEC file.
- The reader never writes into the SPEC file, the images or the spectra.

## Reading the workbook from a script

```python
from lss_core import workbook
wb = workbook.Workbook(workbook.path_for(spec, folder))   # <SPEC file>_reader.xlsx
wb.results(kind='reflectivity')   # rows of the Saved sheet
wb.data('R0001')                   # one result's data
wb.fits(scan=11)                   # its fitted peaks, edges and lines
```

`docs/SCRIPTING.md` ("Workbook") has more.
