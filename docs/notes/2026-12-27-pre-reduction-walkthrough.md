# 2026-12-27: the pre-reduction of each kind of data, then each experiment's own reduction

Third note on the subject, after `2026-12-27-should-pre-reduction-be-centralised.md` (the question and its follow-up on
bit-for-bit). The refactor itself is the task issue filed the same day.

## The owner's words
> "File the relaxed version. Let's talk through performance compromised and gains. Let's also talk through each data
> type pre-reduction and then per experiment reduction. Time to get that sorted. Work on exafs surpassed the rest of
> the fluorescence production chain and so it needs to be the template for other vortex stuff - I doubt xfntr has
> more advanced treatment."

## The shape
Each kind of data goes through one pre-reduction, owned by one module. What leaves it, for every frame, spectrum or
point, is the same four things:
- **counts**, the regions an experiment asks for (a box, a band, a profile, a whole frame, a spectrum window);
- **their counting variance;**
- **one normalisation number** n = (what is divided by) / (gain × 1/T(n) × photon factor …);
- **the correlated terms:** the monitor's relative error, which is one number per frame, and the foils' thickness
  error, which is shared by every frame at one setting.

It also passes on flags (beam off, saturated, empty, calibration mismatch) and its provenance, the factors applied in
words. Each experiment then combines these its own way, as a ratio of sums (Σcounts / Σn) unless its method differs,
and does its own work.

## 1. Pilatus frames (100K and 1M)
Order of the chain:
1. **Upstream, in camserver:** the flat field and the rate (dead-time) correction are applied before the file is
   written. Camserver also sets the count cutoff and marks masked pixels (−2).
2. **Read** (`images.read_pilatus`, cached).
   - The exact flat field (#390) is an option of the reading. Today it is a global, `images.FLAT_FIELD_EXACT`, that
     only the old GUI sets and no recipe records; it moves into the settings and is named in a recipe when it is not
     the default.
3. **Pixel quality:** camserver's mask; saturated pixels (lower bounds, flagged, #388); the bad-pixel pass
   (iterations, factor). The bad-pixel pass is offered on every path. Today GIXOS, GISAXS and the GID Raw view lack
   it; its default (0 iterations) moves nothing.
4. **Pixel errors:** camserver's arithmetic (`pilatus3.pixel_uncertainty`) or √N. They are computed only for the
   pixels a reduction uses. Today every pixel of every frame gets them (see Performance).
5. **The frame's normalisation number:**
   - the divisor: Monc, Monp, the Seconds column or 1;
   - the gain: S_ref/S, Monc's or Monp's;
   - the absorbers: 1/T(n) from the scan's #A;
   - the photon factor: Monc per incident photon at the frame's energy.
   - One lookup turns an energy and a setting into 1/T(n), with one policy for a factor that is not known. Today
     there are four lookups with three error types.
6. **The correlated terms:** the monitor's per frame (the budget model's `MonitorTerms`), and the foils' per setting
   (the patch's prior).

## 2. Vortex spectra (one element or seven): EXAFS is the template
The owner's call, and the code agrees: EXAFS's per-point treatment is ahead of Fluorescence's on the pre-reduction.
Fluorescence is ahead only on per photon and on the fit stage, which both share.

| Step | EXAFS (`exafs.exafs`) | Fluorescence / XFNTR (`Experiment.fluorescence`) | The template |
|---|---|---|---|
| Incident energy | each MCA block's #Energy | the scan's #W | per point (the same number at a fixed energy) |
| Dead time | real/live per point (#@CTIME; the Xspress3 corrects its own) | the same | real/live now; the brief's dead-time models (#612) as options later |
| Absorbers | 1/T(n) at each point's energy, or per scan | per scan, from #W | per point |
| Gain | Monc's, the SR570 #M line | the same | the same |
| Divisor (#921) | Monc, Monp from the scan's column, real time, none | the same | the same, in one place (EXAFS has it twice since round 2) |
| Per photon | at each point's energy, the dark rate not subtracted | at the scan's energy, the dark rate subtracted (`photon_factor` with the rate) | each point's energy with the dark rate subtracted |
| Beam off or slow (Monc < 2000 counts/s) | always left out, counted in the notes | left out only when the monitor rule runs (level ≥ 1) | always left out, counted |
| Several elements | channels combined; a calibration that differs is said | channels combined | as EXAFS |
| Calibration mismatch | counted per scan, said | flagged in the per-element results | as EXAFS |
| Empty window | 0 with one count's error | 0 with error 0 | one count's error |
| Monitor rule (#601) | its own judge: the elastic witness, a step at a Monc drop, a drift on each side of the edge (the edge region by the step only), levels 0–3, the bar, recut without reading again | the shared judge (`monitordoubt`): the elastic witness, Monc/Monp ratio steps with the detector's veto, levels, the bar | one judge with the edge-aware drift where a scan crosses an edge |
| Merge of repeats | ΣIF/ΣI0 point by point | merged in Qz | a ratio of sums, as everything else |
| Output | Athena/Larch file with a provenance header | workbook rows | provenance with every result |

What moves for XFNTR when the template takes over: beam-off points leave even with the rule off, empty windows get
one count's error, and per-point energy gives the same numbers at a fixed energy. What moves for EXAFS: per photon
subtracts the dark rate. Each is a decision with its OUTPUT_DECISIONS row.

The fit stage stays shared and is not pre-reduction: Fit lines, escapes, pile-up, per-element fits and the
live-channel guard. EXAFS's fitted variant already uses Fluorescence's Fit lines.

## 3. SPEC columns (monitors, counters, clocks)
- **Monitors** (Monc, Monp, Monb, Mond): divisors and witnesses. They are never corrected for the absorbers: Monc
  and Monp sit upstream of them.
- **Counters** (the Pilatus sum, the Vortex sum, YAP, APEX2, Pil300K): per point, counts ÷ the divisor × the gain
  × 1/T(n), from the scan's Absorber column where it has one, else its #A.
- **Clocks:** Seconds is the time axis and a divisor; Epoch is the time axis only.

## 4. Each experiment after the pre-reduction (what stays its own)
- **Reflectivity:**
  - per frame, the ROI boxes (signal and background; the spot found frame by frame on the 1M), one point per frame;
  - the scans joined in the patch (joint fit, the foils' prior, between-scan steps), R normalised to 1 below Qc,
    Qoff and R/R_F, the join checks.
  - Its R does not depend on the absorbers (I57).
- **GID:** pinhole maps, each column at its own 2θ, with the response modes. Frames merge into bins as a ratio of
  sums (counts over per-frame weights); cuts and rods come from the map. The normalisation enters only as the
  per-frame weights.
- **GIXOS and the diffuse track:** frames in groups, the Qz profile of a column band, the background profile
  subtracted, neighbours averaged; the track over time.
- **GISAXS:** each frame's q map (griddata), its cuts and the track. The raw-counts mode divides by nothing.
- **Line cuts:** a direction and a range; Sum All as a ratio of sums (the owner's F91), or the old GUI's mean.
- **Fluorescence (XFNTR):** each point's spectrum, then the window sum or Fit lines (escapes, pile-up, per-element
  fits, the live-channel guard); repeats merged in Qz.
- **EXAFS:** each point's line, as a window sum or fitted, against energy; scans merged ΣIF/ΣI0; the Athena/Larch
  file.
- **Alignment:**
  - curves (x against a counter or monitor, over the divisor) and their peak fits;
  - the beam height (sample-height scans) and the beam width (slit scans, counts as recorded);
  - g_l2 and g_l3, the absorber ratio.
- **Dynamics and burns:** GID frames' cuts and spectra on one clock; the dose, a count of photons through the
  absorbers; each burn's per-frame trend.
- **Raw views, the timeline and the dose:** the frame as the pre-reduction gives it; the height fits and motor
  steps; the dose per point.

## 5. Performance (measured here on the public NX file and synthetic data; cProfile)
| Reduction | Cold (first read) | Warm (frames cached) | Pre-reduction's share | Where the time goes |
|---|---|---|---|---|
| Reflectivity, NX 6–9 (96 frames, 100K) | 2.2 s | 0.34 s | 1–13 % | camserver pixel errors 0.43 s (4.4 ms a frame), over whole frames |
| GID map, NX 11 | 29.5 s | 3.0 s | ~1 % | the pinhole geometry (ray geometry, beam response, pixel angles) |
| Cut, NX 6, frames summed | 0.08 s | 0.07 s | 25–32 % | per-pixel normalisation of whole frames |
| Burn, NX 15 | 1.5 s | 1.8 s | ~1 % | the trends' fits |
| Fluorescence, synthetic | 0.64 s | 0.002 s (memo) | negligible | the first call imports scipy |
| EXAFS, synthetic, 3 × 32 points | 0.14 s | 0.03 s | ~2 % | the monitor rule and the rows |

Per frame, measured on synthetic arrays:
- normalising every pixel costs 1.85 ms on a 100K frame (an uncached read is 27 ms) and 20 ms on a 1M frame;
- a region sum and one division costs 0.04 ms;
- the camserver pixel errors cost 4.4 ms on a 100K frame (measured) and about 45 ms on a 1M frame (scaled, not
  measured: NX has no 1M frames).

**Gains:**
1. **The dropdown and the absorbers badge become cheap.** Today a switch reduces every page again: GID's map is
   keyed on the divisor (3 s warm, 30 s cold), and Reflectivity, the cuts and the burns are reduced again too. With
   region sums and per-frame normalisation numbers kept, a switch divides numbers again. For GID that needs its
   merge to keep each frame's sums per bin, so that a new set of weights is one product with no geometry recomputed.
2. **Pixel errors only where used:** for Reflectivity, about 4 ms a 100K frame down to the boxes' few hundred
   pixels, and about 45 ms a 1M frame (estimated).
3. **No per-pixel normalisation** in the cut, GIXOS and GISAXS: 20 ms a 1M frame.

**Costs and compromises:**
1. **Memory for what is kept.** Per-frame region sums are small. GID's per-frame per-bin sums are not: a 500 × 500
   map over 300 frames is 75 million numbers if dense. They must be kept sparse (each frame covers a strip of bins),
   or the map rebuilt as today.
2. **Cache keys.** What is kept depends on the file, the frames, the regions and the geometry, but not on the
   normalisation. A key that misses a setting gives a stale result: the new layer needs tests for exactly that.
3. **The first reduction is not faster:** reading and the experiments' own work (GID's geometry, the fits) dominate.
4. **Numbers move at 1e-16:** accepted for this refactor at a stated 1e-12. A file printed to 4–5 digits changes
   only where a value sits on a rounding boundary.

## 6. Decisions for the owner when the refactor gets there (each moves numbers)
1. XFNTR leaves beam-off and slow points out always, as EXAFS does, not only with the monitor rule on.
2. XFNTR's empty windows get one count's error, as EXAFS's.
3. EXAFS's per photon subtracts the dark rate, as XFNTR's.
4. The dose follows the calibrated-foils preference, as every other absorber factor does.
5. The bad-pixel pass on every Pilatus path (default 0 iterations: nothing moves until it is used).
