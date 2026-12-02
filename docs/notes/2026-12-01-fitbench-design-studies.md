# Experiment-design answers from the fitting bench: XFNTR blanks, XFNTR calibration, the EXAFS k range (#276)

- **Date:** 2026-12-01
- **Topic:** the owner's request of 2026-11-30 (#276): recommendations for experiments from the limits of every fit.
- **How it is known:** measured, on synthetic data only, with the bench's fits through `xrf_tune.run_method`.
  - **Tools:** `tests/tools/xrf_blank_need.py`, `xrf_surface_excess.py` and `xrf_exafs_range.py`.
  - **Pages:** `docs/studies/fitbench/design/blank_need.md`, `surface_excess.md` and `exafs_range.md`. Each gives the
    chain: what was simulated, what each method was told, how each number is scored.
  - Each tool had two reviews, and both reviews' findings were fixed before the full runs.

## Finding

1. **When an XFNTR Qz-sweep blank on clean water is needed** (10 keV beam, the shootout's hard excitation scatter, 29
   lines from 3.0 to 9.5 keV, 100 to 100 000 photons at the curve's peak). The targets are on the systematic error:
   the worst point's bias after one free scale, with counting noise not included.
   - **A blank is needed for lines from 8.0 to 9.5 keV** (Cu K, Zn K and everything up to just under the Compton
     peak), at 0.5 %, 1 % and 2 % alike, at signals up to the highest tried. So the boundary in signal lies higher
     than 100 000 photons at the peak.
   - **Below about 8 keV a fit without a blank meets the target** in most cells: 143 of 154 at 1 %. The
     exceptions, mostly at the weakest signals, are listed on the page.
   - At 1 %, 8 of the 203 cells are still undecided. The page names them, and names the cells where a fit refused
     to give a number.
2. **The XFNTR bulk calibration and the surface excess** (Γ in c·Å; two curves of the shootout, a bulk-only
   calibration at 0.25–4 × the sample's time, 200 replicates):
   - **With the calibration fitted over every Qz point,** a quarter of the sample's counting time is enough for every
     method on both curves: Γ's SD comes within 10 % of a perfect calibration's.
   - **With the calibration fitted below the critical edge only,** even four times the sample's time is not enough
     for the reader's fits or the Bayesian fit. So fit the bulk calibration over the whole Qz range.
   - **The best pairing** is the Bayesian fit for both the calibration and the sample, with pull SD 1.0. Its
     detection limit (Γ₉₅, at 5 % false alarm) is 9.0 c·Å on the hard curve and 10.8 on the measured-detector
     curve; p1p3's is 9.4 and 10.8.
   - **Some methods find a surface excess where there is none:** PyMca +30 to +51 c·Å, XeRay −5, p1p2p3 −0.7 to
     −2.7. These are not usable for Γ as they stand.
3. **EXAFS in fluorescence, with the excitation line moving** (Fe, Ni, Cu, Zn, Ga and Br K; beams to +600 and +1000 eV
   above the edge; 1e3 to 1e5 photons per point):
   - **The Compton peak crosses the family's Kβ just above the edge,** 47 eV (Fe) to 192 eV (Br). Kα is crossed below
     every scan.
   - **The usable k range is set by the counts, not by that crossing,** for the reader's fits, XeRay with the series
     step, the Bayesian fit and PyXRF alike: k 3–4 Å⁻¹ at 1e3 photons per point, 3–9 at 1e4 and 3–11 or 12 at 1e5.
   - Scanning to +1000 eV instead of +600 adds no usable k at these counts: the noise passes the signal first.
   - **Larch** keeps no usable k at 1e3 and 1e4 photons per point, and at most k 3–7 at 1e5: its fit fails as the
     Compton peak crosses Kβ. **PyMca** loses part of the range on several targets with the longer scan.

## What follows

- **These answers are for synthetic excitation scatter.** A real clean-water Qz sweep at 10 keV would test answer 1
  on real scatter; it is row 27 of `docs/DATA_NEEDS.md`.
- **Answer 1's "below about 8 keV a fit without a blank meets the target" may be optimistic on real scatter.**
  - The synthetic scatter puts the Si escape exactly where Reed's fraction puts it, at its size.
  - On the public 6.1 keV blanks the real escape stands 8–36 eV lower and is 1.26–1.36 × Reed's fraction (#364,
    `docs/notes/2026-12-02-escape-fit-and-limits.md`).
  - So wherever an escape sits in a line's box, a fit without a blank may miss where the page says it meets.
  - Row 27's real water sweep is the test. A rerun of `tests/tools/xrf_blank_need.py` with the reader's fits given
    `strip_escapes='auto'` would show how much it matters; it has not been run.
- **The template fit needs a blank at each incident energy,** so it is not run on EXAFS.
- **Two questions are open:**
  - which of the two detection measures (false alarms on stated errors, against the false-signal threshold) an
    experiment should trust (phase 6 note);
  - how far above 100 000 photons the XFNTR blank stays needed.
