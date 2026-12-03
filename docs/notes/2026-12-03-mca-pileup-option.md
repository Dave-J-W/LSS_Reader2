# MCA pile-up: an optional correction, with the resolving time measured from the counts above the beam

- **Date, who:** 2026-12-03, agent on #409 (claimed by gidder; found on a real run, where about 1 % of a line's counts were lost
  at the highest rates and the share of counts above the beam rose linearly with the rate)
- **Answer:** real / live corrects dead time, including pairs the pile-up rejector resolves and throws out,
  but not pairs closer than the fast channel's resolving time τ: those are recorded as one event at the summed
  energy, both photons leave their lines, and the live-time clock counts one event. `lss_core/pileup.py` (no
  GUI, off by default) models it with Poisson arrivals at input rate R per live second and an extending
  window (Knoll ch. 17; Statham 1977, cited from memory):
  - a photon is recorded alone with probability e^(−2Rτ), so a line's area is multiplied by
    F = e^(2Rτ) ≈ 1 + 2Rτ (`pileup_correction(rate, tau, sigma_tau)` → F, σ_F; σ_F = 2RF/(1 − Rτ) · σ_τ);
  - the recorded rate is r = R e^(−Rτ) (`recorded_rate`; R from r by Lambert W, `input_rate`);
  - the counts above the beam (from beam + 3 FWHM to the start of the last channel, which can be an
    overflow bin) are A/N = (1 − q) q p2 + (1 − q)² p3, q = r/R, with p2 and p3 the shares of two- and
    three-photon sums that land in that window, from each spectrum's own shape (`sum_fractions`);
  - `measure_tau(spectra, energy, beam_kev, live)` fits τ by Poisson likelihood through the origin
    (`background=True` adds a constant rate above the beam, and the message flags one over 3σ when it is
    not fitted). It gives no τ (the reason in `message`) with fewer than 3 spectra, under 50 counts above
    the beam, or rates spanning under 2×.
  - First order is enough for Rτ ≲ 0.05; the real case is Rτ ≈ 0.005.
- **How it is known:** test `tests/test_pileup.py`, on an event-level synthetic truth that does not use the
  module's formulae. It draws Poisson arrival times, merges photons within τ = 200 ns, and histograms the
  events. The spectrum has an elastic line at 10 keV, Cu Kα at 8.04 keV and a Compton hump; there are
  8 spectra, rates 2.5k to 25k /s (10×), 4 s live each, with 2Rτ = 1 % at the top. Results:
  - over 60 seeds, |pull| < 1 in 45 and < 2 in 58, pull SD 0.87 (errors a little wide, from scaling
    by √(χ²/dof) only upwards with 7 dof), median σ_τ/τ 3 %;
  - over 400 seeds the mean τ is 200.2 ± 0.3 ns;
  - without the three-photon term it read 199.5 ± 0.3 ns (0.3 % low), because triples land in the
    overflow bin;
  - the line's recorded loss matches 1 − e^(−2Rτ) (1.01 % against 0.995 % at the top, mean of 20 seeds);
  - corrected counts are within 0.03 % of the truth at every rate, and 94 % of the per-spectrum z-scores
    are under 2;
  - τ = 0 changes nothing (F = 1 exactly), and a τ = 0 series reads τ = 0.
- **Not yet:** no control and no wiring. The coordinator calls it. Not checked on real data in this
  commit (public data only). Partial-overlap pile-up (between the line and the sum) is not modelled, so the
  τ measured is the effective one for full summing.
- **Numbers that changed:** none (opt-in).
