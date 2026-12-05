# 4. Pilatus frames

[Contents](README.md) · previous: [Alignment scans](03_specplot.md) · next: [Reflectivity](05_reflectivity.md)

The Pilatus tab shows the frames selected in the frame list, and holds the buttons that start every image
reduction: Reflectivity and Ref Patch ([chapter 5](05_reflectivity.md)), GID Patch and the GID menu
([chapter 6](06_gid.md)), Line/Area Cuts ([chapter 7](07_cuts.md)), Burn Test ([chapter 9](09_burn_tests.md)),
GISAXS and GIOXS ([below](#gisaxs-and-gioxs)).

![The Pilatus tab with one GID frame](../gui/screens/21_pilatus_one_frame.png)

The tab does not always come to the front by itself: for a reflectivity or an sh scan the window stays
on SpecPlot, and a GID burn opens the GID tab ([chapter 1](01_window.md#the-tabs)). Click the tab to see
the frames; they are drawn when it is shown.

Frames of a Pilatus 1M scan are read from `pilatus1m/` and say "Pilatus 1M" in the frame list and in the
frame's title. A 1M scan records no S4 pinhole distance, so its frames use the sample–detector distance.

## Geometry

- **DB Pos[x,y]** ticked: the direct-beam pixel and the sample–detector distance (**SD Dist**) are taken
  from the SPEC file. Untick to type them.
- **Axes:** the image's axes in **Pixels** (Pixel X, Pixel Y), **Angles** (2θ and β), **Q** (Qxy and Qz)
  or **Real space (mm)**: millimetres on the detector from the direct beam, the pixels times the pixel
  size (0.172 mm). In the millimetre view line cuts stay in pixels; the GID map and GISAXS use Angles or Q.
- **Pinhole** (ticked by default): frames taken with the detector arm out of the specular (Det_Th > 1°)
  get their horizontal angle through the S4 pinhole, from the S4–detector distance, each column seeing its
  own 2θ. The vertical angle always uses the sample–detector distance. Untick to use the sample–detector
  distance for both. Why the pinhole matters is explained in the [GID addendum](gid_patching.md).
- Each frame of a reflectivity scan has its own incidence angle, worked out from its Qz, so on an Angles
  axis the reflected beam sits at β = α.

## How frames are shown

- **One or two frames** are shown side by side. **Three or more** play as a **movie** of one large frame
  (the default), or are shown as 4 or 6 tiles sampled first to last ("6 of 41 shown"): the view box beside
  Movie chooses. The **Movie** button plays any two or more. Tiles that show the same ranges (Pixels, or
  one zoom) carry the axis names and tick labels on their outer edges only; in Angles or Q every tile keeps
  its own tick labels.
- **Movie bar:** ◀ one frame back, ▶ play or pause, ▶| one frame forward, a slider, the position, the speed
  (2 frames per second by default; about 10 is the practical top), **Loop**, and the frame's scan, point,
  Qz or 2θ, time, absorber and Monc. With the image focused, the space bar plays or pauses, and the arrow
  keys step (pausing first). The frame list marks the frame on show. The movie plays only while the
  Pilatus tab is in front: it waits for the tab to be shown, and pauses when you leave it. A step redraws
  only the frame, its boxes and its title, not the axes and colour bar, unless it also moves the axes (Angles
  and Q without a zoom: each frame has its own ranges).
- **Colour scale.** One scale for the whole selection, per Monc and corrected for the absorbers, so frames
  can be compared by eye. By default its top is at the 99.999th percentile of the selected frames, with
  the direct beam left out (so one hot pixel cannot set it, and a reflected spot is not saturated), and its
  bottom at the 1st percentile. Until 2026-11-30 the top was at the 99.9th percentile, about 100 times
  lower on reflectivity frames. To fix the scale, type **Min** and **Max** (Enter) or drag the sliders:
  the image follows while you drag, and the limits are kept when you let go. **Full scale**, at the end of
  the Min/Max row, spans the frames' whole range (the sliders' ends, the direct beam included) and is
  kept like typed limits. **Auto scale** beside it goes back to the automatic limits.
- **The colour bar** says what the counts are divided by: "counts / Monc, gain-corrected,
  absorber-corrected" with the gain correction on (the default) in a file that records the Monc gain,
  "counts / Monc, …" in a file that does not, and "counts / incident photon, …" with Monc Photons. A
  change in the monitor menu ([chapter 2](02_normalisation.md#the-monitor)) redraws the frames and the
  line cut on show at once, and the tab stays where it is.
- **Log Int:** a log scale. On by default for reflectivity, GID and GISAXS frames, off for direct-beam and
  dark frames.
- **CMap:** the colour map, viridis by default. **Aspect:** auto or equal.
- **Zoom.** Draw a box with the toolbar's zoom tool. **Fit all** (or the house icon) shows the whole frame;
  **Home** returns to the last box you drew. These two sit in the image toolbar, apart from the colour
  scale's buttons: they change the view, not the colours.

The zoom, colour map, aspect, axes, log choice and typed limits are kept through redraws, frame and scan
changes and the next session. They are reset when another SPEC file is opened. Log choices and limits are
kept per kind of frame (reflectivity, GID, direct beam, …).

## Saturation

Pixels counting too fast are drawn amber, and those where an absorber is needed red. A small red label in
the frame's corner counts them, and the tooltip over the frames explains the colours. The rate is the raw
counts over the counting time, not the per-monitor value the colour scale shows (with background frames
in use, it is worked out on the subtracted frame). In a sum of frames, a pixel above the limit in any one
frame is marked. The cue is for the display only: it changes no number.

- **PILATUS3 frames with a camserver header** (the NX school frames among them): the rate is over the
  frame's own exposure time. Red marks saturated pixels (full counters, which can read below the header's
  `Count_cutoff` where the flat field is below 1) and pixels above 0.95 × Count_cutoff / exposure time.
  Amber marks pixels above 1.5 × 10⁵ counts per second. The label names the band of the brightest pixel:
  green up to 5 × 10⁴, target up to 1.5 × 10⁵, amber up to 5 × 10⁵, red above ("2 px saturated or > … cps:
  absorber needed"). At the beamtime, keep the brightest pixel in the target band: there, at most
  0.5 % of the counts is left wrong after camserver's own rate correction. Choose absorbers by this cue
  rather than by eye: on a log-log plot a 17 % loss at 10⁶ counts per second is less than a tenth of a
  decade.
- **Frames without a camserver header:** amber above 1 × 10⁵ counts per second
  and red above 1.1 × 10⁶ (1.5 × 10⁵ until 2026-11-30), with the point's counting time (SPEC's Seconds).
  The label reads "3 px > 1.1e6 cps: absorber needed". These limits are for the Pilatus 100K; whether such
  frames were already corrected for rate is not known to the reader.

## PILATUS3 frames

The reader recognises a frame of a PILATUS3 by its camserver header. When it also holds that detector's
flat-field file (today the 200K at a 4.5 keV threshold, which took the NX school frames), it:

- reads the values with the flat field applied exactly, where camserver's rounding left it unapplied at
  low counts. Such frames hold decimals, not whole counts; an exported frame shows them;
- gives each pixel camserver's own error instead of √(value) ([chapter 2](02_normalisation.md#the-error-model));
- marks saturation from the header (above);
- leaves saturated points out of Ref Patch and skips the module edge in the reflectivity boxes
  ([chapter 5](05_reflectivity.md)).

Nothing on screen says which kind a frame is; the band names in the saturation label appear only for
frames with a header. The reader trusts the header's flat-field line and does not check it against the
pixels. **Preferences → Reduction options → PILATUS3: as camserver stored, sqrt errors (legacy)** turns
all of this off for frames read afterwards.

## The box close-up

For reflectivity frames, reflectivity burns and direct-beam frames, a panel beside the frame shows the
**counted box**: the
frame zoomed onto the signal box (white), both background boxes (cyan) and some diffuse scattering around
them, on its own colour scale. Drag the splitter to widen it. The same panel is on the Reflectivity tab.

- The outlines are exactly the pixels the reduction sums. Dashed outlines show where the boxes were before
  the peak search moved them.
- Below the picture: the column and row profiles across the boxes, the sums (signal, backgrounds, net ±
  σ), and the **checks**: peak off centre (by more than 25 % of the half-width), clipped (more than 1 % of
  the signal on or beyond the box's edge), a background box 2 px or less from the signal box, saturation,
  the direct beam inside a box. Each check's tooltip gives its reason.
- **Log** switches the close-up's scale and profiles (on by default; one setting for both tabs). It does
  not change the frame's Log Int.
- **per s** (off by default; one setting for both tabs) shows the sums (signal, background, net) as raw
  counts per second: the counts in each box over the counting time, with no monitor and no absorber
  factor, and the raw counts' own errors. That is the rate saturation and absorber choices are judged
  by. The picture and its colour bar stay per Monc. Without a counting time the numbers stay per Monc,
  and the tooltip says so.

Hover the close-up to read the pixel under the cursor.

## Bad pixels

**Bad Pix Corr. Iter.** and **factor** set a bad-pixel pass over every frame as it is read, in every
workflow. A pixel is replaced by the mean of its four neighbours when it is above both
(2 + 2/iterations) × factor × that mean and the frame's noise floor.

- 0 iterations (the default) is off. 1 or 2 passes; the factor runs from 1 to 40, larger being gentler.
- Below factor 10 the pass takes real signal on sparse frames: at factor 4 it removed about half of a real
  point on some sparse high-Qz reflectivity frames.
- For reflectivity, prefer the Reflectivity tab's own pass over the counted box
  ([chapter 5](05_reflectivity.md#bad-pixels-in-the-box)).

Changing either reads the frames again.

## Summing frames

**Sum All** (above the frame list) shows the selected frames as one: counts and monitors added, then
divided once ([chapter 2](02_normalisation.md#summing-frames)). Cuts of a summed frame are summed too.

**Reject outliers**, beside Sum All (off by default, greyed out while Sum All is off), leaves out of the
sum each pixel of a frame that Poisson counting cannot explain from the other frames: a cosmic ray, a
zinger, a flash of a hot pixel. Use it when several exposures taken at the same conditions are summed,
such as GID frames at one angle. Only excesses are left out, and the test is strict: with five frames a
pixel must stand about 6 σ above the others. The image's title says how many pixels were left out, and the
Messages pane how many per frame. The image, GISAXS and the summed cut use it, and a saved cut replays it.

- A sample that changes during the frames (a burn) is read as outliers where it changes most: don't use it
  there.
- It is not applied with the legacy average of Sum All, nor to background-subtracted frames; a message
  says so.

## Background frames

Select frames and press **Background** to put them in the background list (replacing what was there).
Nothing is subtracted yet: select frames in the background list, and their average, scaled by **Fac**, is
subtracted from the frames shown. **Ignore -ve** sets pixels that go negative to zero (it takes effect at
the next frame selection). **Remove** takes the selected frames out of the list; the list's **Select All**
selects them all. Background subtraction is
not yet available from scripts.

## GISAXS and GIOXS

- **GISAXS → Show GISAXS** shows one frame, or the sum of the selected frames, in Q, per Monc. **Export
  GISAXS** writes it as a text file (`_gisaxs.txt`, rows of Qxy, Qz, I, σ). To go back to plain frames,
  select the frames again. The GISAXS view is drawn fast or smooth by **Preferences → Plotting**
  ([chapter 12](12_plots.md#maps-on-screen-and-in-saved-figures)); the frames themselves are always drawn
  pixel by pixel.
- **GIOXS** opens a window of background-subtracted Qz profiles of off-specular frames, averaged over
  **ave frames** frames and **ave points** points. RUN recomputes; **Export** writes each profile as
  `<name>_frame<A>-<B>_gio.txt` and the background as `_bg_gio.txt`.

![The GIOXS window](../gui/screens/90_dialog_gioxs.png)
