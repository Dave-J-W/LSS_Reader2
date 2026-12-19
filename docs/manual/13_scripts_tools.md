# 13. Scripts and the Tools menu

[Contents](README.md) · previous: [Plots](12_plots.md) · next: [Troubleshooting](14_troubleshooting.md)

## Repeating a reduction in a script

Everything the window reduces is done by `lss_core`, a Python package that needs no window and no Qt.
A script therefore gives the same numbers as the window; for reflectivity this is checked byte for byte
against files the window saved.

```python
from lss_core.experiment import Experiment

exp = Experiment('sample_data/NX_school/2026sep/20260923')
result = exp.reflectivity([6, 7, 8, 9])
result.save('dppc')                     # dppc_ref.txt and dppc_rrf.txt
```

Run scripts from the repository folder, or put it on `sys.path`. The same object makes cuts
(`exp.cut`), GID maps (`exp.gid`), fluorescence intensities (`exp.fluorescence`) and burn tests
(`exp.burn`), with the window's defaults and the same options.

**The Script pane** (View → Script) writes the call for what you just did: opening the file, a patch with
your drops, merges and settings, an export, a GID map, a cut, a fluorescence sum or Fit lines
(`flu.fit_lines(...)`, with the Fit setup's settings), File → Export all. A Fit lines result made with the Fit
setup's Model "per-element" or "fit-lines", or whose main result is Combined, is scripted too, with the preset as
the call's `preset=`; only with Method from the conditions on is it not scriptable yet, and the pane says so in
a comment ([chapter 8](08_fluorescence.md#the-main-result-the-sum-or-combined)). Copy it into a script to repeat the
reduction on other scans or files. It is also written to the log. The same calls are the recipes the workbook
keeps, by which Live mode remakes a result ([chapter 11](11_saving.md#results-that-go-out-of-date)).

The [scripting guide](../SCRIPTING.md) lists every call and its options, and what is not scriptable yet
(background-subtracted frames, GISAXS).

![The Script pane](../gui/screens/97_pane_script.png)

## The Tools menu

The **Tools** menu holds the demonstrations and figure generators behind the reader's methods: how each
method was tested on data with a known answer, and the figures in the documents. They are grouped by area:

- Burn tests
- Reflectivity patching
- GID and pinhole geometry
- Monitor, scans, SPEC files
- Fluorescence (MCA)
- Synthetic data sets
- The reader's window and manual
- Made elsewhere (figures made from private data, listed but not regenerable here)

**All tools…** opens the Tools window at its overview (also `python -m lss_toolbox` on its own). An item's
page says what it demonstrates, links its documents, and offers **Settings** (the defaults, or a variation a
document describes, such as a **Quick look** with fewer replicates for a long run), the script's options, the
**Command** it will run, and **Run** (or **Open window** for the interactive demonstrators, **Make and
open** for a synthetic data set). Beside Run: about how long a run takes, then the time so far, then the time
it took. Results can be shown and opened in their folder.

**Studies…** (in the Tools menu, also `python -m lss_toolbox --studies`) opens the Studies window: the
summary and the figures of each study in `docs/studies`, and, once you have downloaded it (by the owner's
invitation), those of the private companion repository `LSS_Reader2-private`. The window finds a clone by
itself when it sits beside the program, or you choose its folder (the choice is kept between sessions). Each
study shows its status (private, candidate, released or never; a study with no header counts as private), its
summary with the figures fitted to the pane, its figures and its files, and a filter finds one by name. The
window only reads: it changes nothing in the studies.

**Data** says what the run reads: synthetic data or the shipped sample (nothing to choose), a SPEC file,
several SPEC files or an archive folder. A page that takes SPEC files has the buttons **Shipped sample (NX
school)** (the default), **SPEC file…**, **Archive folder…** (every SPEC file below it, for items that take
several) and **Open in the reader** (the file open in the reader). A choice that cannot be used says why in
red, and Run waits for another.

**Developer** (in the Tools window's status bar, in a source checkout only) shows the controls for the
repository's own figures: whether they are older than their code, comparing a run with them pixel for pixel,
and **Replace the committed products**. Untick it to hide them.

Some items worth knowing:

- **Open a synthetic data set…** writes a SPEC file with frames or spectra drawn from a known truth and
  opens it in the reader: reduce it and compare with the truth. A good way to learn a workflow. Its kinds
  include GID at several Qz levels and a whole beamtime of every common kind (reflectivity, GID, XFNTR,
  burns, sample-height scans, a Pilatus 1M scan; small, medium or large), and reflectivity and beamtime
  frames can be written as the PILATUS3's camserver writes them.
- **Fit demonstrator (window)…** patches synthetic reflectivity scans by every method, with the truth
  drawn; the space bar draws new noise.
- **Burn line-cut demonstrator (window)…** does the same for the burn-test estimators.
- **Screenshots of every area of the window…** remakes the pictures in this manual.
- **Every control and its tooltip (manual)…** remakes [controls.md](controls.md).

Runs go to `~/.lss_reader/tools/<item>/<date-time>/` (or under `$LSS_READER_TOOLS_DIR`), with a `run.json` recording the command, the times
and the exit code. A packaged build runs the items that need only synthetic data or the sample data shipped
with it (the NX school file and three Pilatus 1M frames), or a SPEC file or archive folder you pick. It hides
the repository's checks, the figures made elsewhere and the items that need private data; its Docs buttons
open the document's page on GitHub. `docs/TOOLS.md` describes every item.
