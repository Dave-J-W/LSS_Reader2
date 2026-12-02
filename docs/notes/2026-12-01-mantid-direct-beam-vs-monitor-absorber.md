# Mantid's direct-beam normalisation against the reader's monitor-and-absorber route (#282)

- **Date, who:** 2026-12-01, Reflection guy (data session), for #282.
- **How it is known:** reading only; nothing was run.
  - **Mantid, read:** the nightly docs of
    [ReflectometryReductionOne v2](https://docs.mantidproject.org/nightly/algorithms/ReflectometryReductionOne-v2.html),
    [ReflectometryReductionOneAuto v3](https://docs.mantidproject.org/nightly/algorithms/ReflectometryReductionOneAuto-v3.html),
    [CreateTransmissionWorkspace v2](https://docs.mantidproject.org/nightly/algorithms/CreateTransmissionWorkspace-v2.html),
    [Stitch1D v3](https://docs.mantidproject.org/nightly/algorithms/Stitch1D-v3.html) and
    [NormaliseByCurrent v1](https://docs.mantidproject.org/nightly/algorithms/NormaliseByCurrent-v1.html).
    The pages give the order of the steps and the property names, but no division formulas. The formulas below
    are put together from that order and are marked *inferred*. Mantid's source was not read.
  - **The reader, read:** `lss_core/experiment.py` (`reflectivity`), `lss_core/reflectivity.py` (`frame_row`,
    `patch`, `patch_choice`, `finish`), `TwoDDetector.py` (`peakLocate`, `sumROI`, `netROI`), `lss_core/patching.py`,
    and `docs/OUTPUT_DECISIONS.md` (the Normalisation, Repeats merged, Reflectivity patch factor and Known ratio rows).

## One point in Mantid (`ReflectometryReductionOne` v2)

Mantid's reflectometers are neutron time-of-flight instruments. One run at one angle θ gives many wavelengths λ,
so one point is one λ bin, at Q = 4π sin θ / λ.

- **Numerator:** the detector counts in the region `ProcessingInstructions` picks, at that λ.
  - `SumInLambda`: the spectra are summed first, then converted to λ.
  - `SumInQ`: each pixel is projected onto a reference angle and summed after normalisation (Cubitt et al. 2015).
  - Background: off by default. With `SubtractBackground` on, it is taken from the spectra in
    `BackgroundProcessingInstructions` (`PerDetectorAverage`, `Polynomial` or `AveragePixelFit`). The page does not
    say at which step.
- **Divided by its monitor:** the monitor spectrum `I0MonitorIndex`, in λ, with its background subtracted over
  `MonitorBackgroundWavelengthMin`–`Max`. By default (`NormalizeByIntegratedMonitors`) this is one number, the monitor
  integrated over `MonitorIntegrationWavelengthMin`–`Max`. Otherwise it is divided bin by bin.
- **Divided by a direct-beam (transmission) run:** `FirstTransmissionRun` is reduced the same way by
  `CreateTransmissionWorkspace`: its detector counts in λ, over its own integrated monitor. The result T(λ) divides the
  reflected signal bin by bin. Two transmission runs (short and long λ) are stitched into one T(λ) first. With no
  run, a polynomial or exponential in λ can stand in (`CorrectionAlgorithm`).
- **So, inferred:** R(λ) = [ (D(λ) − B(λ)) / M ] / [ D_T(λ) / M_T ],
  where D, B and M are the reflected run's detector counts, background and integrated monitor, and D_T and M_T are
  the same for the transmission run.
  - The beam's spectrum, the detector's efficiency per λ and anything in the incident beam cancel in the ratio. That
    holds when the two runs share slits and region (inferred: the pages do not say the slits must match).
  - The pages do not say what the transmission run physically is (straight-through beam, or through the substrate).
    They do not mention a footprint correction.
- **Also:** `RegionOfDirectBeam` (direct-beam pixels within the run itself) is described in the text as a second
  divisor, but it is missing from both property tables. Proton charge (`NormaliseByCurrent`) is a separate algorithm.
  No page read ties it to this reduction.
- **Scale between runs at different angles:** set by `Stitch1D`, not by this algorithm. The factor is the integral
  of the left-hand curve over the overlap divided by that of the right-hand curve. The right-hand curve is multiplied
  by it, by default, and the factor carries its own error. A manual factor can replace it. Overlap points are
  combined as an error-weighted mean.

## One point in the reader (Ref Patch, `Experiment.reflectivity`)

X-rays at one energy: each Pilatus frame is one point at one Qz.

- **Numerator:** the frame is divided pixel by pixel by that point's `Monc` (`peakLocate`). A signal box of
  (slit − 2) pixels a side is then summed around the spot. The mean of two equal boxes, `bg_offset` degrees to
  either side, is taken off: net = S − (B1 + B2)/2.
- **Divided by its monitor:** one `Monc` reading per frame. It is an ion-chamber current counted through a V2F, not
  a photon count. It is a single number, like Mantid's integrated monitor. Ref Patch applies no Monc gain factor.
- **Absorber:** one setting per scan (`#A`). Ref Patch does not multiply by `absfac^n`. Each scan is put on its
  neighbour's scale by one factor at each join:
  - the joint fit across the overlap (the default), or
  - the calibrated foil ratio, when its error is smaller and Monc/Monp shows no slit change (`patch_choice`).

  Repeated scans are first merged as ΣN/ΣM (F81).
- **Absolute scale:** no direct beam is measured. The whole curve is divided by its highest point below Qc
  (`finish`), so the sample's own total reflection plays the direct beam. Without points below Qc, only a typed
  `norm_factor` sets it. The direct beam enters only as a position, the beam pixel from the SPEC header.
- **So:** R = [ (S − (B1 + B2)/2) / Monc ] × Π(join factors up to this scan) / max(R below Qc).

## What differs, and what it would mean for the reader

- **What is divided by what.** Mantid divides by a measured beam, D_T/M_T, at the same λ. The reader divides by the
  plateau below Qc, at the start of the curve only. The joins carry that scale to high Qz.
- **Scale errors.** In Mantid, at matched slits, the slit transmission and the spectrum cancel point by point. In
  the reader, any scale error builds up join by join. That is why the joins' covariance is kept.
- **Footprint.** A direct beam does not cancel footprint spill-over, and neither does the plateau. Neither route
  corrects it, on what was read.
- **Wavelength.** At one X-ray energy, Mantid's T(λ) shrinks to one number per slit and absorber setting. To use it,
  the reader would need a direct beam measured through each absorber setting. With foils, that is close to the
  known-ratio route the reader already has.
- **An independent check of the joins.** `Stitch1D` fits the overlap, which reductus does not (see
  `2026-11-30-reductus-joining-and-errors.md`). Its rule is the ratio of the integrals over the overlap, with an
  error. That is a simple overlap estimator to compare against the joint fit. The comparison has not been run.
- **No reader number changes** from this note, so `docs/COMPARISONS.md` gets no row.
