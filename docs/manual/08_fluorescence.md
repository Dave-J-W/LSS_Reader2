# 8. Fluorescence: the MCA tab

[Contents](README.md) · previous: [Cuts](07_cuts.md) · next: [Burn tests](09_burn_tests.md)

The MCA tab shows the fluorescence spectra of the selected scans, normalised, and reduces each spectrum to
one intensity: a sum over a window, or a fitted line. Plotted against Qz this is an **XFNTR** curve
(fluorescence near total reflection); against the energy, an **EXAFS** or XANES scan.

![The MCA tab after Fit lines](../gui/screens/75_mca_fit_lines_result.png)

The tab has two sub-tabs: **Spectra** (the spectra above, their intensities below) and **Fit check**
([below](#fit-check)), which shows how Fit lines fitted each spectrum.

## The detector

Spectra are read from `vortex/<spec>_<n>_mca` beside the SPEC file: several spectra per file, one per point.

- **The seven-element detector:** the element ticks of the MCA tab's Data strip (below) choose the elements
  summed into one spectrum per point. **All** (the default) is for energy scans; **Centre** selects element 1,
  the central one, for XFNTR. With per-element fits on (Fit setup › Checks and output) the choice is the SPEC
  file's own; off, it is the choice for every file. The frame list
  shows "ch …" for the elements in use. This detector corrects its
  own dead time.
- **The single-element detector:** its spectra are corrected for dead time by real over live time.

## The spectra

- **The tab is in eV.** Every spectrum is drawn in eV, whether the MCA file's `#@CALIB` is in eV or in keV.
  Type the Range in eV too. The Fit setup sub-tab's energies are in keV, as are scripts'.
- **The Data strip** above the sub-tabs (#738) holds the data choices, in view on every sub-tab:
  - the element ticks, All and Centre (a file of several elements only; see above);
  - **normalise:** the monitor to divide by: Monc, **Monc Photons** (per incident photon), Monb, Mond, or
    None for raw counts. Monc uses the gain correction of the monitor badge in the status bar, and Monc
    Photons is one setting for the whole window ([chapter 2](02_normalisation.md#the-monitor));
  - **calibration, from file** (ticked): the energy calibration from the MCA file, energy = a + b·x + c·x².
    The three fields show the file's numbers as written. The channels are counted from the first channel of
    the file's `#@CHANN` line (from 1 when the file has none). Untick to type your own; with 0, 1, 0 the axis
    is in channels;
  - **monitor rule (MCA):** the level of the monitor rule for Sum All and Fit lines, the MCA's own once
    changed here (until then the level of File › Preferences › Monitor doubt);
  - the absorber model in use, shown, with a link to Preferences, where it is set.
- **The Fit setup sub-tab** (after Spectra, #738) holds every choice of the fit: a preset drop-down (the
  built-ins and your own; Custom, with what changed, after an edit), the model the last fit used, and one
  folding part per topic (Line, Width, Escape, Scatter, Background, Statistics and the rest), each with an
  Advanced fold. A preset sets the Data strip too. Every edit is the window's setting at once (the same as
  the Experiment layout and scripts read). **Fit options…** beside Fit lines shows it. While Fit lines runs, the sub-tab and the Data strip are
  greyed until the fit ends or you press Stop fitting.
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
- **Fit lines** fits the line in every selected spectrum. Use it when the background under the line matters,
  which is usual.

The results are listed (x, intensity, error) and plotted below the spectra.

Fit lines runs in the background, so the window stays usable. The status bar shows how far it has got,
with a **Cancel** button; a cancelled fit leaves the list and the plots as they were. Pressing Fit lines
again while it runs does nothing but say so.

### Fit lines: the reader's fit and XeRay

Fit lines fits each spectrum two ways, and shows both:

- **The reader's fit** (circles, "#0 reader's fit"; the black dashed curves over the spectra). The silicon
  escape peaks are handled as Fit setup says (stripped by default); the sum of the selected spectra is
  fitted, over the whole Range, for the line's position and width; then every spectrum is fitted for its
  height and background, by Poisson maximum likelihood. By default the shape is a Gaussian on a quadratic
  background, which follows the spill-over of the elastic scatter. **This is the number that is merged and
  exported in `_flu.txt`.**
- **XeRay** (squares, "#0 XeRay"; the red dotted curves). One Gaussian on a straight line, by unweighted
  least squares, as in XeRay, the program familiar from the Lee group. Its intensity and error are listed at
  the end of each line ("XeRay I σ") and exported in `_flu_xeray.txt`.

Both give the line asked for (the first centre in Fit setup, which should be the element's; the strongest
line when none is given) as its area over the channel width: the same units as Sum All, with the background
removed.

The fitted curves are drawn over each fit's window and stay through redraws (Plot options, Log, Legend);
they go when the selection changes or the spectra's values change.

**Why both.** XeRay is familiar, but its error, √(counts in the window), leaves out the background and is
too small where the background is large; on real data its intensity was rarely within 2 % of the truth.
The reader's fit is more accurate, and its errors are honest. Keep XeRay's numbers for comparison with
earlier work.

Before fitting, Fit lines checks each spectrum's `#@CHANN` line against the channels it holds. If they
disagree, or the line gives a reduction other than 1, the Messages pane says so once: the energies may be
shifted or stretched. The fit runs as usual.

### When the sum shows no credible line

The reader's fit first looks at the line found in the sum of the selected spectra. That line may be far
narrower or wider than the detector makes, or too far from the energy asked for, or the sum may show no line
at all. This happens near the detection limit, or when the element is absent. Fit lines then still gives a
number for every spectrum:

- **The fallback.** Each spectrum is fitted with the line at the detector's width, centred at the energy
  asked for, over the whole Range. The area can be negative; its error is honest when "Detector noise" is
  right. A strong line that sits off the energy asked for is read where the sum puts it.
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

### Fit setup

The **Fit setup** sub-tab (**Fit options…** beside Fit lines shows it) holds every choice of the fit, in
folding parts; each control's tooltip says what it does, and F1 opens its Addendum entry. For the reader's fit:

- **Line:** the shape; **Background:** the terms (any set of constant, slope, curvature and cubic);
- **Peaks and centres:** the number of lines, or their energies in keV (the first given is the one
  reported), and the sensitivity;
- **Window:** the range, from the Range field ("from file") or pinned in keV;
- **Width:** **auto** (the default) takes the detector's width for one spectrum and the sum's for a
  series; **from the detector** fixes it at the detector's resolution at the first energy; **from the sum**
  fits it on the sum of the selected spectra.
- **Detector noise (FWHM):** the detector's own resolution, used wherever the detector's width is. The
  0.12 keV default is an assumption: measure it on the detector in use. The reader remembers that you set it,
  and a preset leaves it as it is.
- **Escape:** **strip** (the default) subtracts each spectrum's escape spectrum before the fit; **auto**
  fits the escape's size on the sum and keeps it as a term of each fit only where it matters under the line;
  **fitted** always does that; **none** leaves the escapes alone. The Messages pane says what auto did. The
  escape matters most at low beam energies (6 keV), seldom at 10 keV.

- **Previews** (right of the controls, below them on a portrait screen): 1, 2 or 4 panels, each refitting
  one point of the selected scans with these settings as Fit lines would fit it there, for the sum fit or
  one element. Click a panel's title to pick another point; ◀ ▶ and "jog all" move them. A change refits
  after 300 ms of quiet (a typed value at once); the dashed ghost is the fit it replaced. They pause while
  Fit lines runs, then show its fit. See the Addendum's "Previews (Fit setup)".
- **Background** (beside 1 / 2 / 4) shows the Background plot below the previews: the hottest point's fit
  from below the line to above the beam, each background piece on its own, solid inside the fit window and
  dashed outside it ("not fitted here"), so you see how the polynomial or the held scatter carries on
  beyond the window. It makes no fit of its own. See the Addendum's "Background plot (Fit setup)".

The per-element fits' line model (tail, step, pulls), the scatter held under the line, their background
and the pile-up correction (Corrections) are in the same sub-tab. Under Advanced, Line has a pull on the
tail's freed length (0, the default: none) and what it pulls toward, and Statistics the per-element fit's
line test (off by default) and its fallback's core. A preset sets them all; an edit makes it
Custom, and **Save as…** keeps it as a preset of your own. The options are kept between sessions, and with the
result in the workbook. The command saved with the fit says which options were used. Under Fit lines the
sub-tab shows the last result and **Save to workbook**.

Fit lines also tests the sum of the selected spectra's raw counts for channel widths that repeat every 2, 3,
4 or 8 channels (a readout's pattern). The Messages pane says what it finds: the period, and how much each
class of channels holds over their common level; when it cannot test (counts that are not whole numbers, or
whose scatter is not Poisson's) it says why. This is a warning only: nothing is said when it finds nothing,
and the fit is not changed. A line's area from a box sum barely sees such a pattern. Counts scaled by a
live-time factor (1.00002 times a whole number, say) are not raw counts: the test is then not made, and the
Messages pane says so as information, not as a warning.

More choices are in the same sub-tab, all off by default (in Preferences › Reduction options before #738):

- **Weights: data** (Statistics) weights each spectrum by its error bars instead of Poisson maximum
  likelihood. It reads weak lines low; use it only to reproduce older results.
- **PyMca beside** (Preset part) also fits each spectrum with PyMca and shows its area beside the
  reader's ("PyMca" in the list, triangles on the plot, `_flu_pymca.txt` on Export). It is worth a look for
  low-energy lines on real scatter; it fails at 10 keV and its error bars can be too small. It needs PyMca5
  installed. Its choice **each** fits each spectrum on its own instead of from the series'
  sum; compare it for a series whose line changes a lot, as through the critical angle. The reader's fit stays
  the value plotted and exported.
- **Method from the conditions** (Statistics) lets Fit lines recognise the
  conditions of the spectra (counts, the scatter, the detector, the type of experiment) and pick among the
  reader's own fits by the fit bench's table. The list's tooltip says what it recognised, what it tried and what
  ran. Unticked, Fit lines runs the reader's fit exactly as set in Fit setup. On the 10 keV water blanks
  its series read worse than that fit, so it is off until it has been tuned there (#488). When it is on, a
single spectrum is fitted at the detector's width with its own errors, as Fit lines as set fits one
spectrum, not at a width of its own: with the energy scale a little off, the spectrum's own width ran away
and read the line about 2.8 times too large (#484).

The old Fit dialog, with Fit, Fit All and Accept, is still there: tick **Legacy Fit dialog** in Fit setup's
Preset part, or Ctrl+click Fit lines.

## Fit check

The **Fit check** sub-tab checks Fit lines four ways. It is drawn only while it is shown; Fit lines brings it
forward when it starts, and steps through the fits when they are in. While Fit lines runs, its button reads
**Stop fitting**: a click stops it at once and leaves the fits and plots as they were (the status bar's Cancel
does the same). The fit runs in a process of its own, so the window stays as quick as before meanwhile.

- **(a) The sum** of the selected spectra as fitted, on a log scale, with the fit window, the line, its
  partner (Kβ for Kα, Lβ1 for Lα), the elastic line and their escapes marked.
- **(b) One fit:** a spectrum with its error bars, the fit, its background, χ²/dof, and the residuals below.
  While Fit lines runs, each spectrum's fit is drawn here as it is made, its title ending "fitting...": XeRay's
  first (grey), then the reader's in its place. Panels (c) and (d) wait for the result. After Fit lines it steps
  through every fit; **Play** does it again. The **spectrum** box, or a click on a
  point of (c), picks one.
- **(c) The result:** the reader's fit, with XeRay and a window sum less side bands beside it. Passes over the
  Qz range are drawn in their own colours, and Qc is dotted on the Qz axis.
- **(d) The partner line's ratio** (Kβ/Kα or Lβ1/Lα) for every spectrum, with the tabulated ratio for K
  lines. **partner ±** sets the partner's fit window (300 eV by default).
- **1 / 2 / 4**, at the end of the row of controls: the Fit check alone (1), or beside one or three panels
  showing Fit lines' fit at fixed points (2, 4). With 2 the extra panel shows the hottest point; with 4 the extra
  three show the Fit setup previews' four default points less the last in scan order, where Play ends in the Fit
  check (an energy scan crossing an edge keeps its weakest point below the edge). With fewer spectra the count
  drops; one spectrum has no extra panel. Each panel's ◀ ▶ or title picks another point; nothing is refitted, Play
  steps only the Fit check, and before Fit lines the panels say "no fit yet". The choice is kept between sessions.

Use it to see a misfit before you trust a curve. The ratio is a check, not a measurement: the side-band sum
reads low when the partner sits in a band, and the tabulated ratio leaves out the detector's efficiency.

## Merging points

Repeated scans give several points at the same Qz. **Merge** merges the points closer than a window on the
x axis into one measurement. The default window is 0.1 × the Qz grid step on the Qz axis (0 otherwise). A
small jitter in Qz (3 × 10⁻⁵ Å⁻¹) is allowed for in the error bars, through the curve's slope at each point.
Choose which scans to merge yourself: one run, one energy, one sample, the same line shape. A Merge drops the
limits and dI_width of Fit lines, which belong to the rows it made.

The list on the right holds one row per spectrum under column headers: the x value (as X-axis), **I** and
**dI**, then, as they apply, **dI width**, **XeRay I** and **XeRay dI**, **PyMca I** and **PyMca dI**; each
header's tooltip says what its column is. A click on a row shows that spectrum's fit in the Fit check, as the
spectrum box does (a merged row is no one spectrum, and shows nothing new). **Delete** removes the selected
rows from the list (Ctrl-click or Shift-click picks several).

## Export and Save

- **Export Integral** writes `<name>_flu.txt` (x, I, σ, with x as chosen in X-axis; its first line is a `#`
  comment saying how it was made). After Fit lines a `#main result:` line says which result the rows are:
  the sum's fit, or Combined (the elements' fits added) where the preset's Main result asks it and two
  elements or more were fitted; where Combined was asked but fewer were fitted it says so and why. With
  Combined the main result, the list, the plot and `_flu.txt` hold Combined's numbers; Save keeps the
  sum's beside them in the workbook, and Export writes them to `<name>_sum_flu.txt`, with the sum's limits,
  width error and pile-up factors as `<name>_sum_flu_limits.txt`, `_width` and `_pileup`. After Fit lines it also writes, as they apply:
  - `<name>_flu_xeray.txt`, XeRay's fit in the same three columns;
  - `<name>_flu_limits.txt`, the 95 % intervals, where the sum's line was not used;
  - `<name>_flu_width.txt`, x, I, dI and dI_width, where the width was fitted on the sum;
  - `<name>_flu_pymca.txt`, with PyMca beside on.
- **Save** stores the result, with all three x columns, any line fits (XeRay's included), and the settings,
  in the workbook. Sums, line fits and merges are saved automatically anyway, and in Live mode a Fit lines
  result is fitted again when its scans grow ([chapter 11](11_saving.md#results-that-go-out-of-date)).
- **Add Files** overlays earlier `_flu.txt` files on the result's plot.

## Energy scans

Energy scans (EXAFS around an edge, or ±dE about it) are plotted against the energy point by point. Set
X-axis to Energy; the absorber factor follows each scan's energy when from E is ticked. All seven elements
are summed by default.
