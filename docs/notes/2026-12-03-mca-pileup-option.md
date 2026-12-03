# MCA pile-up: an optional correction, with the resolving time measured from the counts above the beam

- **Date, who:** 2026-12-03, agent on #409 (claimed by gidder; found on a real run, where about 1 % of a line's counts were lost
  at the highest rates and the share of counts above the beam rose linearly with the rate). Revised the same
  day after review (the clock models, wrong inputs, harmonics, never refusing).
- **Answer:** real / live corrects dead time, including pairs the pile-up rejector resolves and throws out,
  but not pairs closer than the fast channel's resolving time τ: those are recorded as one event at the summed
  energy. `lss_core/pileup.py` (no GUI, off by default, nothing calls it yet) models Poisson arrivals at input
  rate R and an extending window (Knoll, *Radiation Detection and Measurement*, 4th ed., ch. 4 for the
  dead-time models and ch. 17 for pile-up; Statham 1977; both from memory, not checked).
  - **How much real / live already restores depends on the live clock** (`clock`, no default in the
    correction):
    - `'free'`: the live clock runs through the pile-up window (live = real). A photon survives when
      neither neighbour is within τ, e^(−2Rτ). The recorded rate is r = R e^(−Rτ), and R comes from r by
      Lambert W. k = 2.
    - `'stops_at_trigger'`: the clock stops at each trigger for a dead period of a few µs. A follower
      within τ falls in dead time, which real / live already compensates, so r = R and only the trigger
      photon's own loss is left, e^(−Rτ). k = 1. Checked by a brute-force event loop (R = 2.5e4 /s,
      τ = 200 ns, 2 µs dead, 40 s, two seeds): the line's survival was 0.99506 and 0.99518, against
      e^(−Rτ) 0.99501 and e^(−2Rτ) 0.99005; events per live second over R were 0.998 and 0.999 (Poisson
      noise 1e-3).
  - **The correction:** F = e^(kRτ), from `pileup_correction(rate, tau, sigma_tau, clock=...)`, which
    returns (F, σ_F). σ_F = kRF/(1 − Rτ) · σ_τ for `'free'` and k r F σ_τ for `'stops_at_trigger'`.
    `correct_counts` returns (F·c, F·σ, c·σ_F): the statistical part and the part common to the series,
    kept apart so that a series fit can't count τ's error twice.
  - **Check k on the processor's own data before the correction is turned on.** At a fixed sample, step
    the rate (attenuators) and fit ln(counts / monitor × real / live) of a line against the recorded rate.
    The slope is −kτ (`clock_exponent(line, sigma, rate, tau)` → k, σ_k, the nearest clock). The wrong
    clock is off by Rτ, 0.5 % at #409's top rate.
  - **The counts above the beam** (from beam + 3 FWHM to the start of the last channel, which can be an
    overflow bin) are A/N = (1 − q) q p2 + (1 − q)² p3 with q = e^(−Rτ), under both clocks. Three or more
    photons are lumped into the p3 term. p2 and p3 come from each spectrum's own shape (`sum_fractions`,
    which assumes a uniform channel width). The clocks differ in q(r) only at second order, so τ moves by
    about rτ relative (0.4 % here).
  - **Other counts above the beam:** that region is not empty in general. `measure_tau(spectra, energy,
    beam_kev, live, clock=...)` fits τ by Poisson likelihood through the origin. `background=True` adds a
    constant rate (∝ T) and `harmonic=True` a constant share of the events (∝ N, e.g. beam harmonics).
    Pile-up goes as N·r, so a span of rates separates the three. A term that is not fitted is checked and
    flagged when it is over 3σ.
  - **It never refuses where a number can be computed:**
    - 1 or 2 spectra, a span under 2× (written with %.3g) and few counts each give τ ± σ_τ with a flag
      (`flags`) and a word in `message`;
    - no counts above the beam gives τ = 0 with σ_τ the 68 % upper limit;
    - `tau` is None only with no spectra, an empty window or no pair summing into it.
  - **Wrong inputs are flagged, not crashed on:**
    - τ is capped at 0.3 / r_max;
    - the highest peak from beam − 2 FWHM up lying above beam + 1 FWHM is flagged, and so is χ²/dof above
      5 ("the window may hold a line; check beam_kev");
    - an axis reaching beyond 200 is read as eV and converted;
    - a beam_kev off the axis gives None, with the unit named.
  - **Limits, said in the docstring:**
    - partial-overlap pairs (resolved neither by the fast channel nor by the rejector) land between
      max(E1, E2) and E1 + E2, mostly above beam + 3 FWHM for elastic + elastic and elastic + Cu, so they
      do reach the window. τ is then an effective τ, calibrated against the full-sum geometry;
    - the convolved sum peak has the noise √2 × too wide (a real piled pulse has it once), which matters
      only where a sum peak crosses an edge of the window;
    - an effective τ from a summed-element spectrum corrects only while the elements' rate ratios stay
      fixed;
    - use it for Rτ ≲ 0.05. The real case is Rτ ≈ 0.005.
- **How it is known:** test `tests/test_pileup.py`, on an event-level synthetic truth that does not use the
  module's formulae. Both clocks are simulated. `'free'` draws arrival times. `'stops_at_trigger'` draws
  triggers over the live time and chains followers with exponential gaps in the dead time. The spectrum has
  elastic at 10 keV, Cu Kα at 8.04 keV and a Compton hump. There are 8 spectra, rates 2.5k to 25k /s,
  4 s live each. Results (the scratch numbers run, 2026-12-03):

  | | free clock | stops_at_trigger |
  |---|---|---|
  | 60 seeds: \|pull\| < 1 / < 2 | 47 / 59 | 47 / 58 |
  | pull mean, SD | 0.05, 0.83 | 0.04, 0.89 |
  | median σ_τ/τ | 3.2 % | 3.2 % |
  | mean τ, 200 seeds (true 200) | 200.6 ± 0.5 ns | 200.4 ± 0.4 ns |
  | same data, fitted with the other clock | 201.3 ns | 199.6 ns |
  | line loss at the top rate, 20 seeds (model) | 0.995 % (0.995 %) | 0.504 % (0.499 %) |
  | corrected with the right clock, worst rate | 3.5e-4 (3.2 SE) | 1.4e-4 |
  | corrected with the wrong clock, top rate | −0.50 % | +0.50 % |
  | `clock_exponent`, rates 25k to 250k, 20 seeds | k 2.15 ± 0.08 | k 1.02 ± 0.06 |

  `clock_exponent` reads the free clock about 7 % high because it uses r for R; that is enough to tell
  k = 2 from k = 1.
  - **A wrong beam** (series seed 11): 10 gives τ/true 0.98 and no flag; 9.5 gives τ/true 22.5,
    χ²/dof 1277, flagged `window_on_line` and `high_chi2`; 9.0 gives τ capped (60× true) with the same
    flags and `capped`, where before it raised ValueError.
  - **Units:** an eV axis with beam 10 gives the keV result; with beam 10000 it gives None ("outside the
    energy axis, 0 to 20.47 keV (converted from eV); give beam_kev in keV").
  - **Harmonics** (a share of 3e-4 at 20 keV, 20 s live, 20 seeds): through the origin τ reads 9 % high,
    and it is flagged in 20 of 20. With `harmonic=True`, τ/true is 0.99 and h is 3.2e-4.
  - **τ = 0** changes nothing (F = 1; σ_F = 0 only when σ_τ = 0), and a τ = 0 series reads τ = 0.
- **Wiring, when the coordinator does it:**
  - keep it off by default: a preference "MCA pile-up correction" (off), with the clock model as a second
    choice, and no default for the clock until `clock_exponent` has been run on the processor's own rate
    series;
  - measure τ once per detector and setting from a series at one sample (`measure_tau`), store τ ± σ_τ
    with the clock, and apply `correct_counts` to "Fit lines" areas after the real / live normalisation;
  - carry the common part c·σ_F as one scale error of the series, not per point.
- **Not yet:** no control and no wiring. Not checked on real data in this commit (public data only); in
  particular which clock the #409 processor has is not known.
- **Numbers that changed:** none (opt-in).
