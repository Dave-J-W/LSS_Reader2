# SDD count-rate effects: peak shift, width, dead time, pile-up and escape peaks (literature, for #531)

- **Date, who:** 2026-12-09, gidder's research subagent (asked by the owner on #531: research the energy shift with count rate, detector technology and published examples and models, as a committed report with references).
- **Answer:** the summary below; what to test on our data is section 8.
- **How it is known:** reading only. This note read no project data. Every number is the cited authors' own and keeps their conditions, except #531's own two (a centre shift of about 3 eV per Mcps of total rate, and an escape about 1.3× Reed–Ware's), quoted from the brief. "(my check)" marks arithmetic done here on the authors' numbers, "(reasoning)" an inference that no source states, and "(textbook)" memory not checked against a source.

**Summary**

1. **Shift size.** From 10 kcps to 1 Mcps per channel, peaks shift by 0 to about 11 eV. The size and sign depend on the processor, the filter and the unit [4][5][7].
2. **Our slope.** #531's 3 eV per Mcps total is about 21 eV per Mcps per element if the 7 elements share the rate (my check). That is above every tabulated value [4][5], and as large as the upward shifts read from [6].
3. **Causes named.** The baseline moves with rate because the inspector misses low-energy events [1][2]; the ramp or gain is nonlinear [2][3]; temperature [1]. The benchmarks do not explain their own shifts [4][5].
4. **Offset or gain.** An offset shift is the same in eV for every peak; a gain shift scales with E. Two peaks tell them apart [1].
5. **Width.** FWHM grows steadily with rate: 128 eV at 0.05 MHz to 189 eV at 2 MHz output per channel (Mn Kα) [7]. A shorter peaking time buys throughput and costs resolution [4][10].
6. **Dead time.** Paralysable, with τ ≈ 66–82 ns for Xspress3 and 340–410 ns for DANTE's fastest filter [4][7]. Correct with ICR/OCR, taking the ICR from the trigger live time [10]. The ICR itself loses counts [12][14][15].
7. **Pile-up.** The pile-up in [4] equals ICR·τ_PUR/2 (my check): 1–3 % at 0.3–0.6 Mcps per element.
8. **Escape and angle.** The Reed–Ware escape fraction grows as about 1/cos θ off the normal: ×1.15 at 30°, ×1.41 at 45° (my derivation from [28]). Detectors differ [22][21].
9. **Escape with rate.** No source was found. It should behave like a photopeak at E − 1.74 keV (reasoning; [23][28]).
10. **Codes.** PyMca, xraylarch and XRF-Maps have no rate-dependent gain, offset or width [27]–[31].

## 1. Peak position vs rate

The table gives measured shifts for Mn Kα unless stated. Where a cell holds two values, they are for two detectors.

| Source | Detector, processor, filter | Rate | Shift |
|---|---|---|---|
| [4] Table 2 | Vortex 1-element / 4-element, DANTE high-rate (HR) mode, peaking time (PT) 32 ns | 10 kcps → 1 Mcps | −0.8 / −0.1 eV |
| [4] Table 2 | same detectors, FalconX, shortest filter | same | −5.7 / −7.4 eV |
| [4] Table 2 | same detectors, Xspress3 | same | −10.7 / +5.2 eV |
| [4] | DANTE low-energy (LE) mode, PT 320 ns (1-element) / 1024 ns (4-element); XIA XMAP, PT 200 / 100 ns | tested range | < 16 eV (negative, < 0.3 %) / ≤ 7 eV; ≤ 5 / ≤ 8 eV |
| [5] | ARDESIA, DANTE+, PT 320 ns / shortest / longest | from 40 kcps | +3 / +5.3 / −6.2 eV |
| [5] | ARDESIA, FalconX, medium-rate filter / max-throughput filter | same | +3.8 / −6.7 eV |
| [7] | 7-element SDD, Xspress3 | to 2 MHz output per channel | < 5 eV; some channels dip 3–4 eV below 0.25 MHz, then rise |
| [6] | Vortex with CUBE preamplifier, Xspress3 / FalconX | to ~3 Mcps | ≈ +70 / +50 eV (my reading of their figures; the text says "minimal shifts") |
| [3] | 7-cell module, analog shaper ~190 ns, Cu Kα | 80 → 300 kcps per cell | < 1 %; a few % at lower rates |
| [1] | EDS processors in general | low vs high | "as much as 5 eV" |

One processor (Xspress3) shifted two detectors in opposite directions [4], so the sign belongs to the unit as well as the electronics. At 0.3–0.6 Mcps per element, the #531 slope gives 6–13 eV (my check). That is at the high end of the table.

**Models:**

- **Zero and gain [1].** Channel = x0 + g·E, with zero and gain treated separately. Gain can be stable to 0.01 %/°C, but not every processor stabilises the zero. "The baseline may move with count rate, particularly if there are a lot of low energy x rays that go undetected by the electronic pile-up inspector". Some designs are "sensitive to the balance of low and high energy x rays". 1 °C gives at least 1 eV.
- **Reset ramp [2].** It is "not a truly linear ramp because the effective feedback capacitance changes with voltage". "Any uncorrected change in the base-line will lead to … changes in resolution or peak position with time or count rate".
- **Gain nonlinearity [3].** Dominated by the voltage dependence of the detector capacitance.
- **Sign (reasoning).** Missed small pulses raise the baseline estimate, so energies read low, as in #531. Pile-up within the inspection window pulls the centroid up instead [1][2]. Tail pile-up biased energies low in a CdTe system [9].
- **Resets and remedies.** XIA has a baseline filter (8–2048 samples), and a "baseline cut" on Saturn only [10]. Reset periods are 1000 ms or 28 ms, with 600 ns resets [4]; ResetDelay is about 1 µs [10]. A measured effect of resets on position: not found.
- **Pole-zero.** Not found for reset-type SDD preamplifiers. It belongs to resistive feedback (textbook).

## 2. Width and shape vs rate

**FWHM growth.** Mn Kα unless stated.

| Source | Detector, processor | Low rate → high rate |
|---|---|---|
| [7] | 7-element SDD, Xspress3 | 128 eV at 0.05 MHz; then 141, 155, 168 and 189 eV at 0.5, 1, 1.5 and 2 MHz output (worst channel; two channels broader) |
| [4] | DANTE HR, PT 32 ns, 10 kcps → 1 Mcps | 148 → 215 eV / 135 → 182 eV |
| [4] | FalconX, shortest filter, same rates | 179 → 245 eV / 133 → 153 eV |
| [4] | Xspress3, same rates | 163 → 213 eV / 139 → 163 eV |
| [5] | DANTE+, PT 96 ns | 139 eV at 50 kcps → 155 eV at 1 Mcps |
| [5] | FalconX | 141 → 156 eV; high-rate filter 143 → 176 eV at 2 Mcps output |
| [3] | 7-cell module, Cu Kα | 255–330 eV → < 460 eV at 240 kcps per cell |
| [6][8] | Vortex | 127–130 eV → < 200 eV at 2 Mcps input [6]; < 230 eV at 3 Mcps output [8] |
| [12] | 4-element SDD | ≈ 220 eV at 6 keV, above 4×10⁵ cps per element |

**Trade-off.**
- "Increasing this time will generally improve the energy resolution at the expense of decreased throughput" [10].
- In DANTE's LE mode, the dead time τ1 is about 2×PT plus a constant: 570 ns at a PT of 96 ns, and 20.5 µs at 9984 ns. The best FWHM, 136.4 eV, came at a PT of 8192 ns [4].
- The noise width fwhm0 changes with time constant and with rate. Adaptive shaping makes a peak a weighted sum of Gaussians, not a single one [1].

**Shape.**
- The width follows fwhm² = fwhm0² + k·E, with k ≈ 2.48 eV for Si [1].
- Incomplete charge collection (ICC) gives a low-energy tail, about 1 % of the Ti K peak. It pulls centroids low and broadens peaks at 1.84–3 keV and below 1 keV [1].
- Ballistic deficit in large SDDs adds tailing at short process times [2].
- Pile-up adds a high-energy continuum that ends at the sum peak [1][2].
- A physical response model from 0.1 to 30 keV uses five parameters: noise, three for ICC and the front-layer thickness. It includes the escape and the shelf [26].

**Why fits care [1].**
- A 1 eV shift leaves bipolar residuals of about 1 % of the peak height.
- An area error is about half the relative FWHM error, and too broad a profile overestimates the area.
- Two overlapping peaks swap a spurious area of about shift/separation.
- A peak position is known to σx = 0.43·fwhm/√N.

## 3. Dead time

- **Paralysable.** OCR = ICR·exp(−τ1·ICR) [4]. The fitted τ1, and what it means at 1 Mcps (two detectors each):

  | Processor | τ1 | Dead time at 1 Mcps | OCR at 1 Mcps |
  |---|---|---|---|
  | DANTE HR | 411 / 339 ns | 33.7 / 28.8 % | 663 / 712 kcps |
  | FalconX | 199 / 193 ns | 18.0 / 17.6 % | 820 / 824 kcps |
  | Xspress3 | 77 / 66 ns | 7.4 / 6.4 % | 926 / 936 kcps |

  On a 7-element Xspress3 system, τ was 75.8–82.3 ns per channel and the maximum OCR above 4.5 MHz [7]. The vendor's factor is DTF = ClockTicks/(ClockTicks − (AllEvents·EventWidth + ResetTicks)), good to about 3 MHz with EventWidth 75 ns [7].
- **Cascade.** In [14] (CdTe, not an SDD), the fast channel is paralysable with τF = 138 ns. The slow channel behaves as a paralysable stage followed by pile-up rejection, and is corrected with the fast-channel ICR.
- **Definitions.** ICR = Triggers/TriggerLiveTime and OCR = Events/RealTime. Triggers include pile-ups that never reach the spectrum. Events include under- and overflows [10][11].
- **Pitfalls.**
  - Woicik et al. correct point by point and iteratively, and keep the ICR at or below about 70 % of the maximum throughput [12]. The ICR channel has its own dead time; setting it to zero reduces the correction to ICR/OCR [13].
  - A coordination number came out 13 % low at 132 kcps, mainly from fast-channel losses that made the ICR wrong [15][16].
  - Live-time estimators read up to 7.8 % low at 2.2 Mcps, while a measured throughput curve corrected to within 0.6 % [14].
  - Guidance on energy-filter against trigger live time, beyond the ICR definition, was not found. Normalising by the energy-filter live time misses pile-up-rejected events (textbook).

## 4. Pile-up and sum peaks

- **Where they fall.** Sum peaks sit at E_i + E_j, and partial overlaps fill a continuum below them [1][2].
- **What the inspector misses.** It misses low-energy events. [17] gives the detection efficiency and corrections for residual losses and sum peaks. A short inspection constant misses low energies, and a long one cannot separate close pairs [2].
- **Pile-up time resolution τ2** [4], with the pile-up intensity at 1 Mcps:

  | Processor | τ2 | Pile-up at 1 Mcps |
  |---|---|---|
  | DANTE | 53 / 47 ns | 2.7 / 2.4 % |
  | FalconX | 72 / 43 ns | 3.6 / 2.2 % |
  | Xspress3 | 99 / 93 ns | 5.0 / 4.7 % |
  | XMAP | 271 / 166 ns | — |

  Each intensity equals ICR·τ2/2 to within 0.1 percentage point (my check).
- **How codes model it.** A sum peak's intensity scales with the product of the two rates. GeoPIXE sums the products over all line pairs, merges lines within 60 eV, and uses a rejector timing of 100–300 ns [18]. It works well for one dominant element or for majors in fixed ratios [19].

## 5. Si escape peaks

- **Position.** E − 1.740 keV for Si Kα (1.73998 keV in [31]). The Si Kβ escape, at E − 1.836 keV, is a few % of the Kα escape (textbook).
- **Reed–Ware [20].** At normal incidence f = ½·ω_K·(1 − 1/r)·[1 − x·ln(1 + 1/x)], with x = μ(Si Kα)/μ(E). Measurements agreed "quite well".
- **PyMca [28].** It uses x = (μ(line)/sin α_out)/(μ(E)/sin α_in), with α_in = 90° by default. It adds a thin-detector cap and includes all K, L and M lines. Each escape peak gets the parent's rate times f, and the photopeak width at the escape energy with no Hypermet tails.
- **Angle (my derivation).** When μ(E) ≪ μ(Si Kα), the bracket ≈ μ(E)/(2·μ(Si Kα)·cos θ). So f ∝ 1/cos θ: ×1.15 at 30° and ×1.41 at 45°. Geometry alone would need θ ≈ 40° to give 1.3×. For general geometry, "the effect on the escape peak of a change in geometry is not trivial" [21].
- **Measured against model.**
  - Escape-to-parent ratios varied considerably among 9 commercial Si(Li) detectors measured with Fe-55 [22].
  - Escapes were measured from 2.3 to 14.2 keV and compared with calculations at normal incidence [24].
  - The escape probability in SDDs depends on detector angle and element [25].

  The numbers in [22][24][25] were not reached. A quantitative SDD comparison with Reed–Ware was not found.
- **Candidate reasons for 1.3×:** oblique or off-axis incidence [21][28]; the spread of tabulated ω_K and jump ratio, roughly ±10 % (textbook); Compton escape merging with the elastic escape when only the elastic peak counts as parent (reasoning); background under the escape from tails, shelf or pile-up [1][26]; a parent area without its tail [1]; variation between units [22]. The missing Kβ escape is too small to explain it (textbook).
- **Rate behaviour.** Not found. The same chain processes escape events. An offset shift should therefore move the escape by the same eV as its parent, and a gain shift by the fraction (E − 1.74 keV)/E of the parent's shift (reasoning).
- **Width.**
  - Papp et al. separate Fano and noise using parent and escape widths. That treats the escape's width as noise plus Fano at the deposited energy [23].
  - They expect Ge escapes to have no low-energy tail, and call the method "less advantageous" for Si [23].
  - PyMca makes the same assumption [28].
  - A measured SDD escape width beside a parent at the same energy was not found.

## 6. Multi-element detectors

- **Mismatch.** Channel-to-channel gain and offset variations broaden the sum [3]. In [7], the 7 channels' low-rate centroids spread over 5889–5899 eV (5891.4–5894.2 eV after Fe-55 auto-calibration), and some broadened faster with rate than others.
- **Sum of Gaussians (textbook).** For counts n_k, centres c_k and widths σ_k, the summed centre is c̄ = Σn_k·c_k/Σn_k. The summed variance is Σn_k·σ_k²/Σn_k + Σn_k·(c_k − c̄)²/Σn_k.
- **What that means (my check).** A centre spread of 3.5 eV (one SD) widens a 130 eV FWHM by only 0.2 %, and 10 eV by 1.6 %. The centre matters more: if element j's count share w_j changes, or its centre moves by Δc_j, the summed centre moves accordingly (by w_j·Δc_j for a shift). So a sum can drift with no channel changing, for example as per-element elastic rates change, since polarisation makes scatter depend on direction (textbook).
- **One calibration, unequal rates.** Not found.

## 7. How codes handle these

- **PyMca [27][28].** Linear calibration (Zero, Gain); width² = Noise² + 2.3548²·0.00385·Fano·E. Hypermet short tail, long tail and step start fixed (the short-tail area bounded-free unless fixed). Escape as in §5. Pile-up is one fitted scalar `Sum` times a self-convolution of the model. No rate dependence.
- **xraylarch [29][30].** Offset, slope and quadratic calibration (quadratic fixed at 0 by default); σ = √(efano·E + noise²); Hypermet step and tail. Escape scale = fyield·exp(−μ_emit/(2μ_input)), Si Kα only, no angle, thickness unused. Pile-up = amplitude × convolve(total, total). No dead-time or rate term.
- **XRF-Maps / MAPS [31][32][33].** Escape is the summed model shifted by 1.73998 keV and scaled by max(0, a + b·E), default a = 0. Pile-up from user-listed element pairs. Step and tail with offset and linear coefficients. σ² = (FWHM_OFFSET/2.3548)² + 3.58·FANOPRIME·E. No rate dependence.
- **GeoPIXE [18][19].** Pile-up from pair products, with rejector timing, corrected for spatial variation.
- **Hypermet [34].** A Gaussian plus exponential low-energy tails and a step (details of [34] from memory).
- **Athena/Demeter.** Point-by-point dead-time correction for multi-element EXAFS [12][13].

No code was found that models gain, offset or width as a function of rate.

## 8. What to test on our data

1. **Offset or gain:** fit centre against rate for peaks far apart in energy (elastic, a fluorescence line, the escape). Equal eV means offset; ∝ E means gain [1].
2. **Per element:** plot each element's shift against its own ICR, not the total [3][7].
3. **Low-energy load:** does the shift follow the rate of low-energy or sub-threshold events better than the total [1][2]?
4. **Low-rate reference:** compare centres and widths at the lowest rate and at the working rate [2].
5. **Width model:** fit fwhm² = fwhm0² + k·E per rate bin. fwhm0 should rise and k stay fixed; compare with [4][7].
6. **Shape:** test single-Gaussian misfit at high rate [1], and look for a high-energy pile-up shoulder on the elastic [1][2].
7. **Dead time:** fit τ per element with OCR = ICR·exp(−τ·ICR) and compare with the processor's factor [4][7]. Test linearity with attenuators against a monitor [12][14].
8. **ICR source:** confirm the ICR uses trigger live time, and test whether the ICR itself saturates [10][12][15].
9. **Pile-up:** look for sum peaks at 2·E_elastic and at E_elastic + E_line. Compare with ICR·τ2/2 [4], and fit a self-convolution term [28][29].
10. **Escape ratio:** compute Reed–Ware at each element's actual incidence angle [20][21][28]. Include the Compton escape. Check across the scan's energies and between elements.
11. **Escape shift:** take the ratio of the escape's shift to its parent's. 1 means offset; (E − 1.74 keV)/E means gain [1].
12. **Escape width:** compare it with fwhm(E − 1.74 keV) from test 5 [23][28].
13. **Tails:** include the ICC tail and shelf in the parent area before forming the escape ratio [1][26].
14. **Summing:** fit per element, or align before summing. Measure the offset spread and the drift of the rate-weighted centre [3][7].
15. **Peaking time:** if allowed, repeat one scan at a second filter [4][5][10].
16. **Temperature:** log the detector and electronics temperatures; 1 °C gives at least 1 eV [1].

## References

1. Statham PJ. Limitations to accuracy in extracting characteristic line intensities from X-ray spectra. J. Res. Natl. Inst. Stand. Technol. 107 (2002) 531–546. https://nvlpubs.nist.gov/nistpubs/jres/107/6/j76sta.pdf (PMC4863855)
2. Oxford Instruments. Silicon Drift Detectors Explained. OINA/SDDExplained/0212 (2012). https://engineering.temple.edu/sites/engineering/files/Oxford%20EDS-%20Silicon%20Drift%20Detectors%20Explained.pdf
3. Hansen K, Reckleben C, Diehl I, Klär H. A compact 7-cell Si-drift detector module for high-count rate X-ray spectroscopy. Nucl. Instrum. Methods A 589 (2008) 250–258. doi:10.1016/j.nima.2008.02.010
4. Iguaz FJ, Bombelli L, Meo S, Orsini F, Schöder S, Tocchio A, Trcera N, Vantelon D. DANTE Digital Pulse Processor for XRF and XAS experiments. JINST 18 (2023) T06011. doi:10.1088/1748-0221/18/06/T06011 (arXiv:2303.09479)
5. Pedretti B, Ticchi G, Barcella P, Borghi G, Carminati M, Fiorini C. High-throughput X-ray spectroscopy: characterization of the ARDESIA detector with high-end digital pulse processors. J. Synchrotron Rad. 32 (2025) 1403–1413. doi:10.1107/S1600577525007738
6. Barkan S, Saveliev VD, Wang Y, Feng L, Damron EV, Tomimatsu Y. Extreme high count rate performance with a silicon drift detector and ASIC electronics. Biological and Chemical Research 2015, 338–344. http://www.ss-pub.org/wp-content/uploads/2015/11/BCR2015081501.pdf
7. Newville M. Xspress3 Epics Driver with areaDetector 3 (slides, GSECARS, APS 13-ID-E), 6 Oct 2020. https://millenia.cars.aps.anl.gov/software/xspress3/Xspress3_Oct2020.pdf
8. Hitachi High-Tech Science America. Vortex SDD: Silicon Drift Detectors for Science at the Speed of Light (brochure), 2018. https://cdn.eventsforce.net/files/ef-q5vmtsq56tk6/website/1682/vortex_advantages_5.pdf
9. Taguchi K, Frey EC, Wang X, Iwanczyk JS, Barber WC. An analytical model of the effects of pulse pileup on the energy spectrum recorded by energy resolved photon counting x-ray detectors. Med. Phys. 37 (2010) 3957–3969. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2917451/ (author list and title from memory)
10. Rivers M. DXP – EPICS software for XIA Digital Signal Processing Systems, Release 6-1 (2023). https://epics-modules.github.io/dxp/dxpDoc.html
11. Rivers M. dxpSITORO – EPICS support for XIA FalconX, Release 1-1 (2017). https://millenia.cars.aps.anl.gov/software/epics/dxpSITORODoc.html
12. Woicik JC, Ravel B, Fischer DA, Newburgh WJ. Performance of a four-element Si drift detector for X-ray absorption fine-structure spectroscopy: resolution, maximum count rate, and dead-time correction with incorporation into the ATHENA data analysis software. J. Synchrotron Rad. 17 (2010) 409–413. doi:10.1107/S0909049510009064
13. Ravel B. Demeter::Plugins::X23A2MED (documentation). https://bruceravel.github.io/demeter/pods/Demeter/Plugins/X23A2MED.pm.html
14. Abbene L, Gerardi G. High-rate dead-time corrections in a general purpose digital pulse processing system. J. Synchrotron Rad. 22 (2015) 1190–1201. doi:10.1107/S1600577515013776
15. Warburton WK. Comments on "Treatment of EXAFS data taken in the fluorescence mode in non-linear conditions". J. Synchrotron Rad. 11 (2004). https://journals.iucr.org/s/issues/2004/06/00/ot5559/ (PubMed 15496740)
16. Ciatto G, d'Acapito F, Boscherini F, Mobilio S. Treatment of EXAFS data taken in the fluorescence mode in non-linear conditions. J. Synchrotron Rad. 11 (2004) 278–283. https://pubmed.ncbi.nlm.nih.gov/15103116/ (author list from memory)
17. Statham PJ. Pile-up rejection: limitations and corrections for residual errors in energy-dispersive spectrometers. X-Ray Spectrom. 6 (1977) 94–103. doi:10.1002/xrs.1300060211
18. Ryan CG, van Achterbergh E, Jamieson DN. Advances in Dynamic Analysis PIXE imaging: correction for spatial variation of pile-up components. Nucl. Instrum. Methods B (2005). doi:10.1016/j.nimb.2005.01.051
19. CSIRO. GeoPIXE features. http://nmp.csiro.au/GeoPIXE-features.html
20. Reed SJB, Ware NG. Escape peaks and internal fluorescence in X-ray spectra recorded with lithium drifted silicon detectors. J. Phys. E 5 (1972) 582–583. doi:10.1088/0022-3735/5/6/029
21. Statham PJ. Escape peaks and internal fluorescence for a Si(Li) detector and general geometry. J. Phys. E 9 (1976) 1023. doi:10.1088/0022-3735/9/11/040
22. Papp T, Campbell JL. Size and origin of the escape peak in various Si(Li) detectors. X-Ray Spectrom. 30 (2001) 77. doi:10.1002/xrs.459 (abstract only)
23. Papp T, Lépy M-C, Plagnard J, Kalinka G, Papp-Szabó E. A new approach to the determination of the Fano factor for semiconductor detectors. X-Ray Spectrom. 34 (2005) 106–111. doi:10.1002/xrs.754
24. Sioshansi P, Lodhi AS. Escape peak losses in Si(Li) detectors. X-Ray Spectrom. 8 (1979). doi:10.1002/xrs.1300080206 (abstract only)
25. Liao X-L, Liu M-B, Cheng D-W, Shen X-J. Analysis and calculation of escape peaks in silicon drift detectors. Spectroscopy and Spectral Analysis 44(5) (2024) 1297 (abstract only)
26. Scholze F, Procop M. Modelling the response function of energy dispersive X-ray spectrometers with silicon detectors. X-Ray Spectrom. 38 (2009) 312–321. doi:10.1002/xrs.1165
27. Solé VA, Papillon E, Cotte M, Walter Ph, Susini J. A multiplatform code for the analysis of energy-dispersive X-ray fluorescence spectra. Spectrochim. Acta B 62 (2007) 63–68. doi:10.1016/j.sab.2006.12.002
28. PyMca source, Elements.getEscape and ClassMcaTheory. https://github.com/vasole/pymca (src/PyMca5/PyMcaPhysics/xrf/)
29. xraylarch source, larch/xrf/xrf_model.py. https://github.com/xraypy/xraylarch
30. Newville M. Larch: an analysis package for XAFS and related spectroscopies. J. Phys.: Conf. Ser. 430 (2013) 012007. doi:10.1088/1742-6596/430/1/012007 (from memory)
31. XRF-Maps source, src/fitting/models/gaussian_model.cpp. https://github.com/AdvancedPhotonSource/XRF-Maps
32. Nietzold T et al. Quantifying X-ray fluorescence data using MAPS. J. Vis. Exp. (2018). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5931319/
33. Vogt S. MAPS: a set of software tools for analysis and visualization of 3D X-ray fluorescence data sets. J. Phys. IV 104 (2003) 635. (from memory)
34. Phillips GW, Marlow KW. Automatic analysis of gamma-ray spectra from germanium detectors. Nucl. Instrum. Methods 137 (1976) 525. (from memory)
