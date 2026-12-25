# 8. Fluorescence: the MCA tab

[Contents](README.md) · previous: [Cuts](07_cuts.md) · next: [Burn tests](09_burn_tests.md)

The MCA tab shows the fluorescence spectra of the selected scans, normalised, and reduces each spectrum to
one intensity: a sum over a window, or a fitted line. Plotted against Qz this is an **XFNTR** curve
(fluorescence near total reflection); against the energy, an **EXAFS** or XANES scan.

![The MCA tab after Fit lines](../gui/screens/75_mca_fit_lines_result.png)

The **Data strip** across the top of the tab holds the data choices ([below](#the-data-strip)). Under it are
the sub-tabs:

- **Spectra:** the spectra, and below them their intensities.
- **Fit setup:** every choice of the fit, with previews of it ([below](#fit-setup)).
- **Fit check:** how Fit lines fitted each spectrum ([below](#fit-check)).
- For a file of several detector elements, also **Elements**, **Element checks** and **Compare presets**, for
  the per-element fits ([Per-element fits](addendum.md#prefs.per-element-fits) in the Addendum).

A typical session: choose the scans; set the Range on Spectra; check the Data strip; choose a preset on Fit
setup and look at the previews; press **Fit lines**; look at the Fit check; then Export or Save.

## The detector

Spectra are read from `vortex/<spec>_<n>_mca` beside the SPEC file: several spectra per file, one per point.

- **The seven-element detector:** the element ticks of the Data strip choose the elements summed into one
  spectrum per point. **All** (the default) is for energy scans; **Centre** selects element 1, the central
  one, for XFNTR. The frame list shows "ch …" for the elements in use. This detector corrects its own dead
  time.
- **The single-element detector:** its spectra are corrected for dead time by real over live time.

## The Data strip

The strip above the sub-tabs stays in view on every one of them. It says which spectrum is fitted, never how.
From left to right:

1. **elements** (a file of several elements only): the seven ticks, **All** and **Centre**, and "from file"
   (every element the file has) or "pinned" (the ticked ones). An element the file lacks is greyed. With the
   per-element fits on (Fit setup › Checks and output) the choice is this SPEC file's own; with them off, it
   is the choice for every file. The elements a newly opened file starts with, when its workbook holds no choice
   of its own, are set in Fit setup › Checks and output › **Default for new files**, with the per-element fits on
   or off ([Default for new files](addendum.md#mca.fit-setup.default-elements)). With the per-element fits on,
   ticking it leaves the open file as it is. With them off, the row and these ticks are one setting, so a tick
   in the row sums the open file again. A file sums only the default's elements it has, and all of its elements
   where it has none of them.
2. **normalise:** the monitor to divide by: Monc, **Monc Photons** (per incident photon), Monb, Mond, or None
   for raw counts. Monc uses the gain correction of the monitor badge in the status bar, and Monc Photons is
   one setting for the whole window ([chapter 2](02_normalisation.md#the-monitor)).
3. **calibration, from file** (ticked): the energy calibration from the MCA file, energy = a + b·x + c·x².
   The three fields show the file's numbers. The channels are counted from the first channel of the file's
   `#@CHANN` line (from 1 when the file has none). Untick to type your own; with 0, 1, 0 the axis is in
   channels.
4. **monitor rule (MCA):** the level of the monitor rule for Sum All and Fit lines: 0 none, 1 steps, 2
   drifts, 3 strict. Until you change it here it follows File › Preferences › Monitor doubt; once changed, the
   MCA keeps its own level.
5. **absorbers:** the absorber model in use, shown only. The **Preferences** link opens the window where it is
   set.

A preset (Fit setup) sets the first four. A pinned value that does not suit the file in hand (an element the
detector lacks, a calibration pinned on another detector) is said in orange under the strip; the sums and fits
go on with it. The details are in the Addendum's [Data strip](addendum.md#mca.data-strip).

## The spectra

- **The tab is in eV.** Every spectrum is drawn in eV, whether the MCA file's `#@CALIB` is in eV or in keV.
  Type the Range in eV too. The Fit setup sub-tab's energies are in keV, as are scripts'.
- The absorber of a spectrum is the last `#A` above its scan; the Absorber Ratio field gives the factor.
- **Offset Factor** stacks the spectra apart; **LogX**, **LogY**, **Grid**, **Legend**.
- **Lines** (beside the legend's place; "No lines" by default) marks where lines fall on the spectrum, so
  that you can read it by eye before you choose the Range or the line energies:
  - an element: its Kα and Kβ lines (Lα, Lβ1, Lβ2 and Lγ1 for an L line), and their Si escape peaks
    1.740 keV lower, dotted;
  - **Scatter only**, and with any element once the beam energy is known: the elastic line and the Compton
    line at 90°, with their escapes.

  Hover over a line for its energies and their source. The marks are for display only. Only the elements of
  the reader's XRF tables are offered.
- Drag the bar between the spectra and the intensities to share the height; the split is kept between
  sessions.
- **Export Spectrum** writes each selected spectrum as `<name><scan>_<point>_<Qz>_mca.txt` (energy in eV, I,
  σ); **Save** beside it stores them in the workbook. If a new selection was refused (a monitor the MCA data
  does not have), Export Spectrum writes nothing and says why: choose a monitor the data has.

## One intensity per spectrum

Set **Range** (min:max in eV) around the element's line and the background on either side, and choose the
**X-axis** of the result: Frame, Qz (XFNTR) or Energy (EXAFS, the default). The Range is kept between SPEC
files and sessions: one value for all files. Then:

- **Sum All** adds each spectrum's counts inside the window: the simplest measure, which includes the
  background under the line.
- **Fit lines** fits the line in every selected spectrum, with the settings of the Fit setup sub-tab. Use it
  when the background under the line matters, which is usual.

The results are listed (x, intensity, error) and plotted below the spectra.

Fit lines runs in the background, so the window stays usable. When it starts, the Fit check comes forward. While
it runs, the button reads **Stop fitting**: a click stops it at once. The status bar shows how far it has got,
with a **Cancel** button that does the same.

### While Fit lines runs: the plots fill in

The plots fill in as the fits come in, spectrum by spectrum, so you can watch a run and stop a bad one early:

- **the result pane** under the spectra: the reader's fit and XeRay, point by point, its title saying how many are
  fitted ("Fit lines: 5 of 20 fitted"). With the per-element fits, Combined (hollow diamonds) and, with Elements on,
  each element's line;
- **the Fit check:** (b) shows each spectrum's fit as it is made, (c) the result so far, and the extra panels of
  1 / 2 / 4 each fit as it comes; (d) waits for the result. While the per-element fits run, after the sum, (b)
  shows the newest spectrum's fit of one element: the element whose panel you last clicked on the Elements page,
  else the one with the most counts in that spectrum, its title saying which ("last clicked" or "most counts").
  (c) keeps the sum, and the Fit check's play through the sum's fits waits until the elements are done (or
  stopped); a spectrum you pick meanwhile stops that play, as it always does;
- **Elements and Element checks:** the elements' fits so far, redrawn when an element's fit comes, at most once a
  second, and after a slow redraw only once the window has had as long again to itself.

Only the sub-tab on show is drawn; another one shown mid-run catches up at once and goes on live. When the run ends,
its results replace the live drawing. With the method chosen from the conditions (Preferences), each method tried
fills in as it runs, and the Fit check's header names it and says "the method is chosen at the end"; a new method
tried starts the drawing again, and at the end the chosen method's result is drawn once (its numbers may differ a
little from what was drawn). The result list, the Ratio panel and PyMca beside are not live: they are filled in at the end, and the
list keeps the last run's rows until then.

**Stop fitting** keeps what was drawn, marked "stopped at k of n — not saved": k spectra of n were fitted when you
stopped. The mark is in the result pane's title, the Fit check's header and its panel (b), and on the Elements and
Element checks pages where their points came. A stop while the sum is fitted under the Model **two-models** leaves
those two pages with no points of this run: they show the last run's per-element fits, unmarked, as before. Nothing
of a stopped run is saved: the list, the results, the workbook and the exports are as they were. The mark goes when
a result lands, when you run Fit lines again, open a file, make new rows (Sum All, a merge) or take the spectra out
of the selection. New rows made while the sum is fitted leave the run drawing until you stop it; then the new rows
are drawn, with no mark.

A stop during the per-element fits writes none of the elements and keeps the sum, which is saved as before. The
elements' drawing is marked "elements stopped at k of n, not saved; the sum is saved". Where nothing saves the sum
(automatic saving off in Preferences, or the workbook's write access given up), the mark ends "the sum is kept"
instead. A fit that fails puts the plots back as they were.

### Fit lines: the reader's fit and XeRay

Fit lines fits each spectrum two ways, and shows both:

- **The reader's fit** (circles, "#0 reader's fit"; the black dashed curves over the spectra). The silicon
  escape peaks are handled as Fit setup says (stripped by default); the sum of the selected spectra is
  fitted, over the whole Range, for the line's position and width; then every spectrum is fitted for its
  height and background, by Poisson maximum likelihood. **This is the number that is merged and exported in
  `_flu.txt`**, unless the preset asks for Combined ([The main result](#the-main-result-the-sum-or-combined)).
- **XeRay** (squares, "#0 XeRay"; the red dotted curves). One Gaussian on a straight line, by unweighted
  least squares, as in XeRay, the program familiar from the Lee group. Its intensity and error are listed at
  the end of each line ("XeRay I σ") and exported in `_flu_xeray.txt`.

Both give the line asked for (the first centre in Fit setup, which should be the element's; the strongest
line when none is given) as its area over the channel width: the same units as Sum All, with the background
removed.

With a file of several elements and the per-element fits on, Fit lines then fits each element too. The
Messages pane and the element sub-tabs show those fits.

The fitted curves are drawn over each fit's window and stay through redraws (Plot options, Log, Legend);
they go when the selection changes or the spectra's values change.

**Why both.** XeRay is familiar, but its error, √(counts in the window), leaves out the background and is
too small where the background is large; on real data its intensity was rarely within 2 % of the truth.
The reader's fit is more accurate, and its errors are honest. Keep XeRay's numbers for comparison with
earlier work.

Before fitting, Fit lines checks each spectrum's `#@CHANN` line against the channels it holds. If they
disagree, or the line gives a reduction other than 1, the Messages pane says so once: the energies may be
shifted or stretched. The fit runs as usual.

Fit lines also tests the sum of the selected spectra's raw counts for channel widths that repeat every 2, 3,
4 or 8 channels (a readout's pattern). The Messages pane says what it finds: the period, and how much each
class of channels holds over their common level; when it cannot test (counts that are not whole numbers, or
whose scatter is not Poisson's) it says why. This is a warning only: nothing is said when it finds nothing,
and the fit is not changed. A line's area from a box sum barely sees such a pattern. Counts scaled by a
live-time factor (1.00002 times a whole number, say) are not raw counts: the test is then not made, and the
Messages pane says so as information, not as a warning.

### When the sum shows no credible line

The reader's fit first looks at the line found in the sum of the selected spectra. That line may be far
narrower or wider than the detector makes, or too far from the energy asked for, or the sum may show no line
at all. It may also be another element's line, or the scatter peak: when another element's line lies as near
the line found as the energy asked for does, and the sum shows that element by another of its lines (the
height the line table gives it, against a flat background), the line found is that element's. Mn Kβ then
does not pass as Fe Kα or Dy Lα, nor Fe Kβ as Er Lα, and the fallback below fits that element's lines in the
Range beside the line asked for, so the element asked for reads only what is there. It keeps them only where
they fit the sum better by its BIC (the χ² plus a cost for each line); otherwise it fits the line asked for
alone, and its note says why. This happens near the detection limit, or when the element is absent. Fit lines then still gives a number for every spectrum:

- **The fallback.** Each spectrum is fitted with the line at the detector's width, centred at the energy
  asked for, over the whole Range. The area can be negative; its error is honest when "Detector noise" is
  right. A strong line that sits off the energy asked for is read where the sum puts it.
- **A model below zero.** Where the sum's fitted model (its peaks and background) goes below zero inside the Range,
  no count rate matches it there, so the fit does not describe the sum there. Fit lines says so in the fallback's
  note (or the line test's notes, where the line passed), in the Messages pane and in `_flu.txt`'s header, and the
  Fit check's panel (a) shows a short note. The numbers are as fitted. It happens most where the Range lies between
  two strong lines whose flanks come in from outside, and the background bends below zero between them.
- **How you see it.** These rows are drawn in another colour. Their tooltip says why the fallback ran and how
  it was fitted. The Messages pane says so too, and `_flu.txt`'s header (and the workbook's label) ends with
  "fallback: …".
- **The 95 % limits.** Each spectrum's 95 % interval is kept beside it. Export writes the intervals to
  `<name>_flu_limits.txt`, never into `_flu.txt`. Where an interval reaches zero, quote its upper end only.
- **Caveat.** The fallback's error assumes the detector's width. Until you have set **Detector noise** in
  Fit setup › Width for your detector, that width is an assumption, and a wrong value moves both the numbers and
  the limits.

A line asked for outside the Range gives the area at the asked energy from what the Range holds of the line,
flagged. With **Fallback** off in Fit setup › Statistics (Advanced), each spectrum's number is the unchecked fit,
at the sum's line as found, flagged the same way. Only missing input (no line energy, no Range, or no channel in
it) gives no number.

### dI_width: the error from the line's width

Where the line's width was fitted on the sum of the series, each row also shows **dI_width**: the part of
the area's error that comes from the uncertainty of that width. It is kept apart from dI.

- It is the same for the whole series. **Leave it out** when you compare spectra of one series (ratios,
  trends, an XFNTR curve's shape): there it cancels.
- **Add it to dI in quadrature** for a single number, or to compare with another series.
- Export writes x, I, dI and dI_width to `<name>_flu_width.txt` beside `_flu.txt`.
- It is largest for weak lines and for lines wider than the detector's. It is not shown for the fallback or a
  fixed width (no width was fitted), nor after a Merge or a deleted row.

## Fit setup

The **Fit setup** sub-tab, after Spectra, holds every choice of the fit. **Fit options…** beside Fit lines on
Spectra brings it forward. Each control's tooltip says what it does; F1 over it opens its Addendum entry, which
says why.

![The Fit setup sub-tab after Fit lines, on a portrait screen: the Data strip at the top, the preset bar and the parts, the last result and Fit lines, then the four previews](figures/mca_fit_setup.png)

The controls are on the left, and the previews on the right. On a portrait screen the previews are below the
controls, as here. Every edit is the window's setting at once: the Experiment layout and scripts read the
same settings, and a change made there shows here.

### The preset bar

1. **Preset:** choose one. The built-ins come first, a ladder of line models from "Gaussian, straight
   background" to "Tail, scatter held with the rate blur"; the window starts at "Tail, scatter held". Your own
   presets follow them, after a line. Each item's tooltip says what it is. A preset sets every control on the
   sub-tab and in the Data strip, but not the **Detector noise** or the **Pile-up** correction: those belong to
   the detector, not the method.
2. **Custom and the "changed:" line.** Change any control and the name becomes **Custom**, with a line saying
   what changed, such as "from Tail, scatter held · changed: step off". Change it back and the preset's name
   returns. A new file never makes a preset Custom: rows that come from the file (the range, the centres, the
   elements, the calibration) are compared by "from file" or "pinned", not by value.
3. **Save as…** keeps the settings as a preset of yours, under a name you type (a built-in's name cannot be
   taken; an existing one of yours is replaced after you confirm). **Rename…** and **Delete** act on a preset
   of yours while it is chosen and not Custom; Delete asks first. Your presets are kept in the preferences.

Choosing another preset drops your edits without asking: press Save as… first to keep them.

The **model line** below the bar says what the last Fit lines run used, not what the controls ask: the model and
the main result, the sum's fit (its peak shape, background terms, width, escape and weights), each element's
line model as their fit used it, and after "Not as asked" anything it could not do as asked (such as Combined
asked on a file of one element). It fills after the sum's fit, and again with the elements' part after their fit;
a file of one element gets the sum's part only. A file just opened reads "no fit yet". An orange line, **Fit lines leaves out: …**, appears only when the
settings ask for something Fit lines cannot do yet (today the rate blur, which needs count rates the files
do not give).

### The parts

Under the bar, one folding part per topic. Click a part's title to fold or open it. Each part shows its main
rows; the rest are in its **Advanced** fold. **show all Advanced** opens every fold at once.

| Part | What it controls | Main rows | In Advanced |
|---|---|---|---|
| Preset | Which fit makes which result, and what runs beside it | Model, Fitting code (greyed: only the reader's is built), Legacy Fit dialog, PyMca beside | PyMca's SNIP width and area |
| Target | The element and line family fitted | Element and family; "Guessed" shows what the fit guesses from file | |
| Family lines | The family's other lines | Family's lines (none, edge, window), Ratios | Other lines |
| Window | The energy range fitted | Half-width, Window (greyed), Range in keV | |
| Inputs | What the file gives: beam, edge, dead-time factors, live time, count rates | Shown only; the overrides are greyed | |
| Peaks and centres | The peaks looked for and their centres | Peaks, Most peaks, Least prominence, Fix centres, Centres in keV | |
| Line | The line's shape | Peak shape, Tail, Tail held, Step, Step held | The pulls, the FWHM bounds, freeing the tail or step, the tail length's pull |
| Width | Where the line's width comes from | Fixed FWHM, Width from, Detector noise | Noise from the elastic |
| Escape | The Si escape peaks | Si escape (none, strip, auto, fit), Escape's scale | |
| Scatter | The elastic and Compton scatter held under the line | Scatter held, Elastic, Compton, Rate blur, Rate law's detector | Rate-law file |
| Background | The background under the line | Background terms (the sum's), Background source, Background terms (the elements') | |
| Corrections | Dead time and pile-up | Dead time (shown), Pile-up, tau, its error; whether the next Fit lines corrects these files | |
| Statistics | Weights and the tests on each point | Weights, Method from the conditions | Fallback, Limits, Line test, Fallback's core |
| Checks and output | The main result and the checks | Main result, Per-element fits, Default for new files (no row of the preset), Fit check partner, Merge window | |

A few things to know when you use them:

- **"from file" or "pinned".** Range, Centres, Element and family, and the Data strip's elements and calibration
  have a small drop-down in front. "from file" takes the value from the data (the Range field, the line asked
  for); the value shows greyed. "pinned" fits the value you type, in keV, in place of the file's. A pinned value
  that does not suit the file is said beside it.
- **Greyed controls** say why in their tooltip: a feature not built yet, or a control that acts only with
  another ticked (Elastic, Compton and Rate blur need Scatter held; Tail held needs Tail).
- **Detector noise** (Width) is the detector's own resolution. The 0.12 keV default is an assumption: measure it
  on the detector in use. The reader remembers that you set it.
- **Escape:** strip (the default) subtracts each spectrum's escape spectrum before the fit; auto fits the
  escape's size where it matters under the line; fit always does; none leaves the escapes alone. The escape
  matters most at low beam energies (6 keV), seldom at 10 keV.

Each part's Addendum entry explains its rows: [Preset](addendum.md#mca.fit-setup.preset),
[Target](addendum.md#mca.fit-setup.target), [Family lines](addendum.md#mca.fit-setup.family),
[Window](addendum.md#mca.fit-setup.window), [Inputs](addendum.md#mca.fit-setup.inputs),
[Peaks and centres](addendum.md#mca.fit-setup.peaks), [Line](addendum.md#mca.fit-setup.line),
[Width](addendum.md#mca.fit-setup.width), [Escape](addendum.md#mca.fit-setup.escape),
[Scatter](addendum.md#mca.fit-setup.scatter), [Background](addendum.md#mca.fit-setup.background),
[Corrections](addendum.md#mca.fit-setup.corrections), [Statistics](addendum.md#mca.fit-setup.statistics) and
[Checks and output](addendum.md#mca.fit-setup.checks).

### Rows that act on one fit only

Fit lines fits the sum of the series, and with a file of several elements each element too (the per-element
fit). Most rows now set both fits, and they carry no label. Under the default Model, **two-models**, a row that
still acts on one fit says so after its label and in its tooltip:

- **"· sum fit only":** Legacy Fit dialog, PyMca beside (and its Advanced rows), Window's Half-width, the first
  Background terms row, and Method from the conditions.
- **"· elements only":** the Line part's Tail, Tail held, Step, Step held and every Advanced row; the whole
  Scatter part; Ratios and Other lines (Family lines); Background source and the second Background terms row;
  Line test and Fallback's core (Statistics); and Per-element fits.
- **"· check/output":** Fit check partner and Merge window, which set a check, not a fit: the Fit check's
  **partner ±** box and the share of the Qz grid step the Merge window proposes.

The words depend on the Model row (Preset part). Under **per-element** and **fit-lines** the "sum fit only" and
"elements only" words go, because there one fit applies the row to the sum and the elements alike. They stay,
under every model, on the rows that act on one fit by their nature: Legacy Fit dialog, PyMca beside and its two
Advanced rows, Background source and Per-element fits. Under **per-element**, four rows say **"· series seed
only"**: the first Background terms row, Most peaks, Least prominence and Fix centres. Each sets only the fit of the
series' sum that seeds each point's fit, not the points' fits; the second Background terms row sets those. Peaks
has no such words, since it acts on the seed alone at 0 or 1 and on every fit at 2 or more. Change the Model, or
choose a preset of another model, and the labels follow at once. Under **fit-lines** the fit takes only the sum's settings, so the rows it does not read
(the Line part's Tail, Tail held, Step, Step held and all its Advanced rows; the elements' Background terms and
Background source; the whole Scatter part; Other lines and Ratios in Family lines; Line test and Fallback's core)
are greyed, their tooltip saying "fit-lines (rung 0) fits with the sum's settings."

Family's lines **window** acts on both fits: the Sum places the family's groups by the same rule as each element,
and only where the series' sum shows one of them. Fallback and Limits act on the elements only with Line test on, and
say so in their labels.

### Fit lines on this sub-tab, and the lock

Under the parts are the last result (the sum's fit and each spectrum's, also in the Messages pane), **Fit
lines** and **Save to workbook**. Fit lines here is the same as on Spectra. Save to workbook saves the last fit
into this SPEC file's workbook, as Save does on Spectra.

While Fit lines runs:

- the window brings the Fit check forward;
- the Fit lines button reads **Stop fitting**;
- on Fit setup, the parts, the preset bar and Save to workbook are greyed, and an orange line reads
  **fitting… (Stop to change)**; the Data strip is greyed and says the same;
- the previews pause and keep what they show.

The settings stay locked until the fit ends or you press Stop fitting. The rest of the window stays usable.

### The previews

The previews show what the settings do to the fit before you run Fit lines. Each panel refits one point of the
selected scans with the settings on the left, as the Model in force fits it there. Under **two-models** the Sum
panels are Fit lines' sum fit and the Element panels the per-element fit; under **per-element** and **fit-lines**
both are the one engine's fit, its Sum and its elements, as Fit lines then makes them. Each panel equals the
series' fit at that point.

- **1, 2, 4** choose how many panels. The sub-tab starts at 4.
- **The points.** By default they depend on the type of experiment:

  | Experiment | The four points |
  |---|---|
  | Energy scan crossing an edge | the weakest point below the edge, the first above it, the hottest, the last |
  | Energy scan with no edge | the first, a third, two thirds, the last |
  | XFNTR curve | low Qz, near Qc, the peak, high Qz |
  | Series in time | the first, the hottest, the middle, the last |

  With two panels they are the weakest and the hottest point; with one, the hottest. One spectrum gets one
  panel. Where two roles fall on one point, a panel shows "another point".
- **Moving them.** Each panel's title names its role, the point, its beam energy or Qz and, with several scans
  selected, its scan. Click the title to pick another point from a list; its ◀ ▶ step that panel. **jog all**
  moves every panel together: ◀ ▶ by one point, ◀◀ ▶▶ by a tenth of the scan.
- **Sum or Element.** One drop-down for all panels: **Sum** shows the fit of the series' sum, as Fit lines makes
  it under the Model in force; **Element N** shows that element's fit. Element is greyed, with the reason beside
  it, while the per-element fits are off, the file has no per-element spectra, or no per-element fit of these
  spectra has been made yet. Fit lines makes one.
- **What each panel draws.** The data and the model over the fitted window. Above the plot: χ²/dof and the
  line's area with its error. **ghost** draws, dashed, the fit the last refit replaced, so you see what your
  change did. **components** draws the model's parts (the background and each line; for an element also the
  held scatter and the line's core, tail and step); **stacked** draws them as stacked areas. **log** sets a log
  intensity axis. Ghost, components and log are ticked at first.

**What a refit is, and when it happens.** A panel refits its point with the line's shape held from the fit of
the whole series, as the Model in force fits that point. A change to a setting that the series' fit depends on (most
settings of the sum's fit) first fits the series again, in the background; meanwhile the panels say
"refitting the series' sum…" and keep their ghosts. A change of a drop-down, tick or spin box refits 300 ms after
your last change; a typed value refits when you press Enter or leave the field. Jogging or picking a point
refits only the panels on show.

The previews fit only while Fit setup is on show. With no scan selected they say "select a scan". While Fit
lines runs they pause; afterwards they show Fit lines' own fits, with ghosts of what they replaced. Before Fit
lines they show every selected spectrum: Fit lines' monitor rule may leave some out.

The Addendum's [Previews](addendum.md#mca.fit-setup.previews) gives the timings and the details.

### The Background plot

![The Fit setup sub-tab with the Background plot shown below the previews: the data from below the line to above the beam, the polynomial solid inside the fit window and dashed outside it, and the stripped escape peak](figures/mca_fit_setup_background.png)

A fit's background is fitted inside its window only. The Background plot shows "how the background options
can model the excitation scatter over a larger energy range" (the owner's words). Use it to choose between a
polynomial and the held scatter: see which one follows the data beyond the window.

1. Press **Background**, beside 1 / 2 / 4. The plot opens below the panels; press again to hide it.
2. It shows the hottest point's fit, for Sum or for the element the drop-down shows. It makes no fit of its
   own: it draws the fit the previews already hold.
3. It runs from 1 keV below the line or 2.4 keV below the beam, whichever is lower, to 0.8 keV above the
   beam energy. Without a beam energy, it is the fit window widened by 1 keV each side.

What it draws:

- the data;
- each background piece on its own: the polynomial, the held elastic and Compton peaks, the family's lines at
  the window's edge, and the Si escape ("stripped before the fit" where it was stripped);
- their total, with the fit window shaded and the scatter's windows marked.

**Solid and dashed.** A piece is solid inside the fit window, where it was fitted, and **dashed** outside it,
marked "not fitted here" in the legend. Outside the window a piece is only carried on from the fit inside.

**Peaks the model does not cover** are marked with a dotted line and labelled. The known ones are named first:
the Si escape of the elastic peak, of a fitted line, of a stronger peak, or of the Compton peak, with
"(stripped before the fit)" or "(not modelled)". Any other peak gets the table's lines near its energy, each
with a question mark ("not modelled: Fe Kβ?"), or "not modelled: a peak at … keV". The energy alone cannot
tell two lines apart, so a name is only a guess. **Auto-detected peak labeling**, under the plot, sets how far
above its surroundings a peak must stand to get a label: off, 3σ, 4σ or 5σ, 4σ by default. A lower choice shows
weaker peaks but labels noise more often (at 4σ, about 1 stretch with no peak in 150 on made-up data; at 3σ about 1
in 8); a change relabels the plot at once, with no refit.

The line under the plot says which fit it shows. For the Sum it says the scatter is not held (the sum's fit
carries the scatter in its polynomial); the other pieces are still drawn. Whether the plot is shown is not kept
between sessions. The Addendum's [Background plot](addendum.md#mca.fit-setup.background-plot) has the
thresholds and the details.

### Older choices on Fit setup

These settings were in Preferences › Reduction options before the Fit setup sub-tab came. All are off by
default:

- **Weights: data** (Statistics) weights each spectrum by its error bars instead of Poisson maximum
  likelihood. It reads weak lines low; use it only to reproduce older results.
- **PyMca beside** (Preset part) also fits each spectrum with PyMca and shows its area beside the
  reader's ("PyMca" in the list, triangles on the plot, `_flu_pymca.txt` on Export). It is worth a look for
  low-energy lines on real scatter; it fails at 10 keV and its error bars can be too small. It needs PyMca5
  installed. Its choice **each** fits each spectrum on its own instead of from the series'
  sum; compare it for a series whose line changes a lot, as through the critical angle. The reader's fit stays
  the value plotted and exported.
- **Method from the conditions** (Statistics) lets Fit lines recognise the conditions of the spectra (counts,
  the scatter, the detector, the type of experiment) and pick among the reader's own fits by the fit bench's
  table. The list's tooltip says what it recognised, what it tried and what ran. On the 10 keV water blanks its
  series read worse than the reader's fit as set, so it stays off until it has been tuned there.
- **Legacy Fit dialog** (Preset part) brings back the old Fit dialog, with Fit, Fit All and Accept; Fit lines
  then reads **Fit (legacy)**. Ctrl+click on Fit lines runs the other one once.

## The main result: the sum or Combined

**Checks and output › Main result** chooses which result the list, the plot and `_flu.txt` hold:

- **the sum's fit** (every built-in): the reader's fit of each spectrum's sum over the elements;
- **Combined**: the elements' fits added. It needs a file of two elements or more, with the per-element fits on.

Both are always saved. After Fit lines:

- `_flu.txt` has a line `#main result: …` after its `#preset:` line, saying which it holds: "the sum's fit",
  or "Combined (the elements' fits added)". Where Combined was asked but fewer than two elements were fitted,
  or the elements' fits were stopped, it says the sum's and why.
- The workbook's fluorescence result names it the same way in its settings.
- Under Combined, Save keeps the sum's rows beside Combined's in the workbook, labelled "the sum's fit (not the
  main result)". Export writes them to `<name>_sum_flu.txt`, with the sum's limits, width error and pile-up
  factors as `<name>_sum_flu_limits.txt`, `_sum_flu_width.txt` and `_sum_flu_pileup.txt`. After a Merge or a
  deleted row the two no longer pair, and Save says it leaves the sum's out.

**What cannot be scripted yet.** Since #809 a result made with Preset › Model **per-element** or
**fit-lines**, or with Main result **Combined**, is scripted like any other: its recipe carries the preset
(`flu.fit_lines(..., preset=...)`, with `elements=True` where the elements were fitted), and Live mode remakes
it. Only with **Method from the conditions** on (Fit setup › Statistics) are those rows not remade yet. The
Script pane says so, and for those two models so does Fit lines, in the Messages pane
([chapter 11](11_saving.md#results-that-go-out-of-date)). The default model, **two-models**, with the sum as
the main result, is scripted and remade as before. The Experiment layout writes the sum's rows whatever Main
result says.

## Fit check

The **Fit check** sub-tab, after Fit setup, checks Fit lines four ways. It is drawn only while it is shown;
Fit lines brings it forward when it starts, and steps through the fits when they are in. The fit runs in a
process of its own, so the window stays as quick as before meanwhile.

- **(a) The sum** of the selected spectra as fitted, on a log scale, with the fit window, the line, its
  partner (Kβ for Kα, Lβ1 for Lα), the elastic line and their escapes marked.
- **(b) One fit:** a spectrum with its error bars, the fit, its background, χ²/dof, and the residuals below.
  While Fit lines runs, each spectrum's fit is drawn here as it is made, its title ending "fitting...": XeRay's
  first (grey), then the reader's in its place. (c) fills in with the result so far, and (d) waits for the result. After Fit lines it steps
  through every fit; **Play** does it again. The **spectrum** box, or a click on a
  point of (c), picks one.
- **(c) The result:** the reader's fit, with XeRay and a window sum less side bands beside it. Passes over the
  Qz range are drawn in their own colours, and Qc is dotted on the Qz axis.
- **(d) The partner line's ratio** (Kβ/Kα or Lβ1/Lα) for every spectrum, with the tabulated ratio for K
  lines. **partner ±** sets the partner's fit window: 300 eV by default, or what Fit setup › Checks and output ›
  Fit check partner says. The box takes that row's value whenever a preset is applied or the row edited; you may
  still change it here for the session.

Use it to see a misfit before you trust a curve. The ratio is a check, not a measurement: the side-band sum
reads low when the partner sits in a band, and the tabulated ratio leaves out the detector's efficiency.

### 1 / 2 / 4: fixed points beside the Fit check

![The Fit check at 4 panels, on a portrait screen: the four plots of the Fit check, and below them three panels at fixed points](figures/mca_fit_check_4.png)

The **1 / 2 / 4** switch, at the end of the Fit check's row of controls, keeps some points in sight while you
step through the others:

- **1** (the default): the Fit check alone.
- **2**: one more panel, at the hottest point.
- **4**: three more panels, at the previews' four default points less the last in scan order, where Play ends
  in the Fit check. On an energy scan across an edge these are the weakest point below the edge, the first
  above it and the hottest.

The panels are beside the Fit check, or below it on a portrait screen. Each panel's ◀ ▶ or title picks
another point. With fewer spectra there are fewer panels; one spectrum has none.

These panels show the fits Fit lines stored; nothing is refitted. They are not previews: they do not follow
the Fit setup's settings, and they have no ghost, components or log ticks. Before Fit lines, and while it runs,
they say "no fit yet". Play steps only the Fit check. The choice of 1, 2 or 4 is kept between sessions.

## Merging points

Repeated scans give several points at the same Qz. **Merge** merges the points closer than a window on the
x axis into one measurement. The window proposed is 0.1 × the Qz grid step on the Qz axis (0 otherwise); Fit
setup › Checks and output › Merge window sets that share. A small jitter in Qz (3 × 10⁻⁵ Å⁻¹) is allowed for in the error bars, through the curve's slope at each point.
Choose which scans to merge yourself: one run, one energy, one sample, the same line shape. A Merge drops the
limits and dI_width of Fit lines, which belong to the rows it made.

The list on the right holds one row per spectrum under column headers: the x value (as X-axis), **I** and
**dI**, then, as they apply, **dI width**, **XeRay I** and **XeRay dI**, **PyMca I** and **PyMca dI**; each
header's tooltip says what its column is. A click on a row shows that spectrum's fit in the Fit check, as the
spectrum box does (a merged row is no one spectrum, and shows nothing new). **Delete** removes the selected
rows from the list (Ctrl-click or Shift-click picks several).

## Export and Save

- **Export Integral** writes `<name>_flu.txt` (x, I, σ, with x as chosen in X-axis; its first line is a `#`
  comment saying how it was made). After Fit lines a `#main result:` line says which result the rows are
  ([above](#the-main-result-the-sum-or-combined)); under Combined the sum's rows go to `<name>_sum_flu.txt`.
  After Fit lines it also writes, as they apply:
  - `<name>_flu_xeray.txt`, XeRay's fit in the same three columns;
  - `<name>_flu_limits.txt`, the 95 % intervals, where the sum's line was not used;
  - `<name>_flu_width.txt`, x, I, dI and dI_width, where the width was fitted on the sum;
  - `<name>_flu_pileup.txt`, x, the pile-up factor F, its error σ_F and the intensity's error from tau, I·σ_F/F, where the pile-up correction ran;
  - `<name>_flu_pymca.txt`, with PyMca beside on.
- **Save** stores the result, with all three x columns, any line fits (XeRay's included), and the settings,
  in the workbook. Sums, line fits and merges are saved automatically anyway, and in Live mode a Fit lines
  result is fitted again when its scans grow ([chapter 11](11_saving.md#results-that-go-out-of-date)).
- **Add Files** overlays earlier `_flu.txt` files on the result's plot.

## Energy scans

Energy scans (EXAFS around an edge, or ±dE about it) are plotted against the energy point by point. Set
X-axis to Energy; the absorber factor follows each scan's energy when from E is ticked. All seven elements
are summed by default.
