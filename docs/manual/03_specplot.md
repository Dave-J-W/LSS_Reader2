# 3. Alignment scans: the SpecPlot tab

[Contents](README.md) · previous: [Normalisation](02_normalisation.md) · next: [Pilatus frames](04_frames.md)

SpecPlot draws any column of the selected scans against any other: motor scans, slit scans, half-cuts,
sample-height scans, absorber scans. Selecting a scan brings this tab to the front. For an sh scan or a
reflectivity it stays in front once the frames are read; GID frames and other images then open the
Pilatus tab, and a GID burn the GID tab ([chapter 1](01_window.md#the-tabs)).

![SpecPlot of a sample-height scan](../gui/screens/11_specplot_motor_scan.png)

## Plotting

- **X:** the column for the x axis. By default the scan's first column; an hklscan is plotted against the
  index it moves (L when nothing moves).
- **Y1:** the column on the left axis, by default the last (the detector counter). **Y2:** a second column
  on the right axis.
- **Normalize by** (ticked by default) and the list beside it: what each Y column is divided by. Monc
  when the scan has it, otherwise the column before the last; any column of the scan; or **Monc Photons**,
  per incident photon. Monc and Monc Photons take the gain correction of the monitor badge; Monc Photons
  is one setting for the whole window ([chapter 2](02_normalisation.md#the-monitor)). The Y axis says what
  it is divided by, for example "Pilatus / Monc (gain-corrected)". A scan whose detector is Monc itself
  (Y1 = Monc) starts with Normalize unticked, so Y1 is the raw Monc and not Monc ÷ Monc = 1; tick it again
  if you want it, and it stays ticked while you replot that selection. The next scan whose Y1 is not the
  normalisation column gets the tick back.
- **per s:** the Y columns as counts per second, the counts over the point's counting time (the Seconds
  column), with the counts' own relative error. Use it to judge saturation and absorber choices; with Monc
  Photons, Monc itself is shown in photons per second. While Normalize divides by a monitor or a counter,
  the counting time is divided out already, so per s is greyed out and shown ticked; your own setting
  comes back when Normalize is unticked. Normalized by a position (H, K, L, a motor), per s applies.
  Ticking per s never changes Normalize. A scan without a Seconds column stays in counts, with a message.
  Both boxes are also in the monitor badge's menu, on any tab.
- **LogX, LogY, Grid, Legend.** A log axis with nothing positive to show stays linear, with a note in the
  status bar.
- **Point #** (on) labels each point with its index in the scan, 0, 1, 2, … Numbers that would overlap are
  hidden; zoom in and they come back.
- **Time_s** and **Time_from_start_s**, offered as x columns, put the selected scans on one true time axis
  or each scan from its own start. The item's tooltip says how the times were obtained.

Several scans can be plotted together; the legend names them.

## The automatic fit

For an **alignment scan**, the reader fits the scan plotted (the last one selected, when several are) and
writes the result in the plot's title, with the fit drawn dashed. Alignment scans here are sh scans, the
alignment scans within a series, and scans of one motor over a range that belong to no series, such as
slit scans. Data scans (reflectivity, GID, XFNTR, energy scans, burns, any scan of a data series) and
scans whose motor does not move are not fitted: their title is the file and scan number alone. The shape
fit means nothing on them, and it was most of the time a selection took. In the NX school file, scans 4,
5, 10 and 13 are fitted. A script can still fit any scan (`Experiment.curve(scan, x, y, fit=True)`).

The fit is one of:

- as a **peak** (Peak=, Cen=, FWHM=), an **edge** (a half-cut: Edge= and Edge Width=, the edge width being
  the beam's FWHM) or a **box**, a plateau (Cen=, Width=, Edge widths=), whichever fits best; the legend
  says which ("Fit (peak)", and so on);
- **not at all** when the scan's background alone describes it (a flat noisy line, or a ramp such as the
  Epoch column). No fit line and no fitted numbers are drawn.

Selecting a fitted scan again reuses its fit. Turn on **View → Residuals above fits** to see how well the
fit describes the scan.

## Sample-height scans

A sample-height scan (sh, or sh with oh: an `a2scan` of both is an *sh scan*, which belongs to the series
after it, [chapter 1](01_window.md#the-left-panel)) plotted against sh gets a second fit: a
**super-Gaussian**, drawn
dash-dotted in purple. The title's last line gives its FWHM in µm, its exponent p, and, for comparison,
how well a plain Gaussian fits (χ²/dof).

- p = 2 is a Gaussian; a larger p is flatter-topped. A usable scan is wide and flatter than a Gaussian:
  at this beamline, a FWHM of about 65 µm or more. The reader gives the numbers; the judgment is yours.
- The peak fit of a height scan is made only when the signal is at least twice its background and its
  FWHM is over 20 µm.
- A scan with no reflected beam (the peak not 10 σ above its edges) is not fitted.

The Timeline tab draws every height scan of the session with this fit ([chapter 10](10_timeline_compare.md)).

## Export and Save

- **Export** writes one text file per selected scan, named after the scan and the columns:
  `<name>_<scan>_<x>_<y>[_<monitor>].txt`, with x, y and its error, as plotted (per s included); with Y2
  set, a second file for Y2.
- **Save** stores the curves and the fit in the SPEC file's workbook, with a note. SpecPlot curves are raw
  data, not a reduction, so they are not saved automatically.

## The Calculations menu

Three small calculations from alignment scans. Each opens a window that shows its result as text; nothing
is applied to the reader's settings.

- **g_l2:** from the centres of two or more sh scans at different incidence angles (fitted on SpecPlot),
  fits the crystal-to-sample distance g_l2 and an offset, from centre = offset − g_l2 · sin α.
- **g_l3:** the same fit on oh scans, giving g_l2 − g_l3 (g_l3 being the sample-to-detector distance)
  and an offset.
- **abs ratio:** from an absorber scan, fits the ratio per absorber unit, the source intensity and a dead
  time. It uses the counter chosen in SpecPlot's Y1. The ratio is not copied into the Absorber Ratio field:
  type it there (with from E unticked) if you want to use it.

Tick **Centers:** in the g_l2 or g_l3 window to type the centres instead of using the fitted ones.
