# How reductus joins reflectivity scans and propagates errors, against the reader (#277)

- **Date, who:** 2026-11-30, main man (#277, from the owner's software comparison).
- **How it is known:** reading the source of reductus 1.0.1, the PyPI release, package `reductus.reflred`
  (`steps.py`, `joindata.py`, `scale.py`, `util.py`, `load.py`, `dataflow/lib/err1d.py`). The paper (Maranville,
  Ratcliff & Kienzle, *J. Appl. Cryst.* 51, 1500–1506, 2018; [arXiv 1804.11248](https://arxiv.org/abs/1804.11248))
  was **not** read: the session's proxy refuses arXiv. Nothing was run. reductus is public domain (the
  Unlicense), so its code may be borrowed freely.

## Answers

1. **The overlap rule:** reductus does not fit a scale on overlaps.
   - Its `join` step merges points measured at equivalent angles into one point. The angles are equivalent
     when θ_incident and θ_detector agree within 0.5·Δθ and the resolutions Δθ within 0.002·Δθ; these are the
     defaults.
   - The merge is a Poisson average, ΣN/ΣM (`util.poisson_average`). Each point's counts N and monitor M are
     inferred from its rate y and error Δy (M = y(y+1)/Δy², N = yM).
   - Points at slightly different angles are mixed without widening ΔQ; the code marks this as a TODO.
2. **How scans get onto one scale:** they are assumed to be on one already, after two steps:
   - `normalize` divides by the monitor (or time);
   - `divide_intensity` divides by a measured incident beam, matched by angular resolution (the slit openings)
     or, on Candor, by slit 1.

   Each slit setting thus has its own measured direct beam. The rest:
   - Attenuators are read from the file on Candor (a transmission per attenuator, with a polynomial and its
     covariance).
   - `scale.estimate_attenuation` is a stub that raises `NotImplementedError`.
   - Otherwise a scale is set by hand (`rescale(scale, dscale)`).
3. **The error terms:**
   - **Counting:** Poisson.
   - **Monitor:** Poisson too, √M (a zero monitor count is given variance 1), or a uniform time step when
     normalising by time.
   - **Hand scale:** a hand-set scale's error, and the covariance of a fitted dead time, background field or
     Candor attenuator polynomial, are folded into each point's variance.
   - **Propagation:** linear (`err1d`), with the points independent.
4. **What is kept as a covariance:** nothing between points. A scale's error enters each point's variance, the
   diagonal only. That is the case `docs/PHYSICS_ISSUES.md` P4 describes: downstream fits come out
   overconfident. The reader keeps the covariance of its joins (`lss_core.uncertainty`, C-rows on patching).
5. **Reading our data:** there is no SPEC or Pilatus loader. `load.py` knows NCNR NeXus (`.nxs.*`), Candor
   (`.nxs.cdr`) and laboratory X-ray formats (`.raw`, `.ras`, `.xrdml`).

## What it means for the reader

- **reductus is not an independent check of the reader's joins.** Its scale comes from a direct beam measured
  at each slit setting, and no overlap is fitted. ChemMatCARS reflectivity changes absorber foils within a
  scan, with no matched direct-beam measurement, so the reader must find each step from the overlaps (the joint
  fit, the default since 2026-11-22). Running NX 6–9 through reductus (#278) would compare only normalisation
  and the merge of repeated points, and only after writing a loader. The join itself would not be compared.
- **One rule agrees exactly:** repeated points merged as ΣN/ΣM. That is the reader's F81 merge of identical
  scans.
- **One rule differs on purpose:**
  - reductus gives the monitor Poisson errors, √M, right for a counting monitor.
  - The reader's monitor `Monc` is an ion-chamber current, amplified (SR570) and counted through a
    voltage-to-frequency converter (V2F), not a photon count (`docs/PHYSICS_ISSUES.md` P3). Its default is a
    fixed 0.04 % (`errors.MonitorModel`, the owner, 2026-11-17), measured on the beamline's own monitor
    (`docs/reports/monitor_noise.md`).
  - √M would claim 0.1 % at 10⁶ counts and 1 % at 10⁴, which is neither.
- **For an independent check of overlap-fitted joins**, another tool that does fit overlaps is needed.
  - Mantid's `Stitch1D` scales by the ratio of the curves over their overlap. That is from memory and not
    checked; #282 reads Mantid.
- **What could be borrowed:** reductus's merge tolerances in units of Δθ, and its note that mixing nearby angles
  should widen ΔQ (the mixture-variance formula in `joindata.py`). Both bear on the reader's sQz (#168).
