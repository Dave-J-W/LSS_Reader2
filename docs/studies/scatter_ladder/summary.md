# The scatter peak held under the line: rungs 4 and 5 on synthetic edge scans (#632)

#632 is the task that puts the ladder of per-element line models into the reader for its next release (the owner's request of 2026-12-13). This page measures rungs 4 and 5, the scatter peak held under the line (`lss_core/fitcore/scatter.py`, wired into `lss_core.fitcore.elements.fit_elements` as `scatter='model'` and `'model_rate'`), against a known truth on synthetic edge scans. Every number on the page is in `numbers.csv`, written by `fitstudies/scatter_ladder.py` from the tables beside it.

**The best case.** The generator (`tests/synthetic/mca.py`) and the scatter model share their physics: the model is a port of the bench's scatter model, which was written to match the generator. So these numbers are what the method gives when its model is right. The check on real spectra was made on the owner's private data and is described in words in `lss_core/fitcore/scatter.py` ("The port, checked on the real scans"); it is not remade here.

## In short

- **The held scatter.** Fitted below the edge and held above it, the scatter in the line's window came within 1.59 % of the drawn scatter at 95 % of 54 points (median -0.36 %, from -2.56 % to +1.05 %). The points come from only 6 shape fits, one per seed, and share each seed's offset (one seed's median runs from -0.88 % to +0.69 %). The three worst (-2.56 % to -1.99 %) all lie at beam = edge + 0.15 keV, with ordinary sizing fits (deviance per degree of freedom at most 1.10) and no words; every other point came within 1.37 %. As a share of the line, the error is within 0.03 % at 95 % (largest 0.04 %).
- **No scatter held** (rungs 1 to 3 alone) reads the line low on this case: the Gaussian rung by -1.45 % (median, mean pull -7.2), the tail rung by -2.44 % against its own truth (mean pull -12.1). Without the scatter held, the fit's straight background is its only term for the scatter's curved low side under the line.
- **Rung 4** (the scatter held) on the Gaussian rung reads +0.55 % (median, from +0.26 % to +1.05 %, mean pull +2.9, pull SD 1.09); on the tail rung -0.10 % (mean pull -0.4, pull SD 1.19).
- **Rung 5** matters only where the rate blurs the scatter. A made-up law blurs the scatter above the edge by 0.1 to 0.4 Mcps added, each rate meeting every point once over the seeds; the line and background are drawn as on the plain scan. On the same blurred data, rung 5 less rung 4 is +0.07 % of the truth (median, from +0.001 % to +0.58 %; farthest from 0 at beam = edge + 0.05 keV, median +0.34 %). Against rung 4 on the plain scan, rung 4 on the blurred scan differs by -0.10 % (median, from -0.56 % to +0.13 %; -0.12 % at 0.4 Mcps added, -0.31 % at the point nearest the edge), rung 5 by -0.02 % (from -0.17 % to +0.25 %). That pairing has a spread of its own: rung 1 on the two scans differs by -0.13 % to +0.16 %, since their scatter is drawn apart. The law here is invented; no measured law ships with the code (#632's caveats).

## SL1: how the held scatter is made, and how close it comes

![SL1](SL1_held.png)

**SL1a** is one point above the edge. The scatter's shape is fitted once on the sum of the 12 points below the edge (where there is no line), then at each point above the edge only its sizes (elastic and Compton) and a shift are fitted, on the sizing window away from the line, with the other lines there fitted beside it. The shape so sized is held under the line. Here the spectra are sized as drawn; SL2 strips the escapes first, as `fit_elements` does. **SL1b** scores it: the held scatter over the drawn one in the line's window, every point and seed (a colour per seed, so per shape fit). **SL1c** gives the same error as a share of the line: about what it moves the line's area by, less what the fit's free straight background takes up of a smooth error. **SL1d** blurs the scatter with a rate kernel at 0.05 to 0.4 Mcps added, at two beams (the generator's shape given, so only the kernel differs). At the highest rate rung 4 (no blur held) is -16.08 % off at beam = edge + 0.1 keV (median; -0.33 % of the line) and -7.72 % at edge + 0.3 keV (-0.08 % of the line), where the scatter under the line is smaller; rung 5 (the true kernel held) is +0.20 % and -0.12 % (+0.004 % and -0.001 % of the line).

The shape fits: 6 of 6 ok, the angle within 0.10 degrees of the drawn 95, the noise within 0.7 eV of the drawn 120 eV, 26 s each (median). The sizing fit's deviance per degree of freedom: median 1.05. Words from `held_scatter`: 0 points of 54. Largest shift fitted (none drawn): 0.6 eV.

## SL2: the line's area by rung

![SL2](SL2_ladder.png)

Three detector elements of different noise, 4 points below the edge and 6 above, fitted by `fit_elements` as the reader will run it (the Si escapes stripped at Reed's fraction first, its default; the scatter's shapes fitted from each element's below-edge sum). The truth is the line's Kalpha photopeak; for the tail rung, the photopeak with the line's own low tail (1.01 % of the photopeak here), which that rung counts in its area.

| rung | area / truth - 1, median | lowest to highest | mean pull | pull SD |
|---|---|---|---|---|
| 1: Gaussian, no scatter held | -1.45 % | -3.06 % to +0.05 % | -7.2 | 4.06 |
| 2: Gaussian + step, no scatter held | -1.45 % | -3.06 % to +0.05 % | -7.2 | 4.06 |
| 3: tail, no scatter held | -2.44 % | -4.03 % to -0.96 % | -12.1 | 3.99 |
| 1 + 4: Gaussian, the scatter held | +0.55 % | +0.26 % to +1.05 % | +2.9 | 1.09 |
| 2 + 4: Gaussian + step, the scatter held | +0.50 % | +0.22 % to +1.02 % | +2.7 | 1.09 |
| 3 + 4: tail, the scatter held | -0.10 % | -0.55 % to +0.44 % | -0.4 | 1.19 |

With the scatter held, the Gaussian rung reads +0.55 % above the photopeak (median), between the photopeak and the photopeak with the line's own low tail (1.01 % above it): it seems to take part of that tail into its area, where the tail rung counts all of it (a reading of these numbers; no scan here was drawn without the tail). Rung 2's step (its height below the line per keV, as a share of the line's area), fitted on the sums, came out at most 1.3e-15 per keV with no scatter held, so there rung 2 reads as rung 1 (areas within 4.1e-07 %); with the scatter held it came out up to 0.046 per keV, and rung 2 + 4 reads within 0.05 % of rung 1 + 4. The generator's shelf, 0.2 % of the line spread flat from zero to the line, is 0.0002 per keV, so that step takes up something else, not separated here.

The blurred scan (the scatter above the edge blurred by 0.1 to 0.4 Mcps added, each rate at every point once over the seeds, the line not blurred; **SL2b** and **SL2c** show each point against the plain scan's rung 4, the same line and background drawn, by rate and by the beam's distance from the edge):

| rung | area / truth - 1, median | lowest to highest | mean pull | pull SD |
|---|---|---|---|---|
| 1: no scatter held | -1.48 % | -3.06 % to +0.02 % | -7.1 | 4.08 |
| 1 + 4: the scatter held, no blur | +0.41 % | -0.10 % to +1.14 % | +2.2 | 1.29 |
| 1 + 5: the scatter held, the true law | +0.57 % | +0.18 % to +1.18 % | +2.9 | 1.16 |

Rung 4 on the blurred scan less rung 4 on the plain scan, median by rate added: -0.10 % at 0.10 Mcps, -0.02 % at 0.15 Mcps, -0.07 % at 0.20 Mcps, -0.11 % at 0.25 Mcps, -0.19 % at 0.30 Mcps, -0.12 % at 0.40 Mcps. By the beam's distance from the edge: -0.31 % at edge + 0.05 keV, -0.32 % at edge + 0.10 keV, -0.08 % at edge + 0.15 keV, -0.03 % at edge + 0.20 keV, -0.09 % at edge + 0.30 keV, -0.07 % at edge + 0.40 keV.

Fit time per scan of 10 points and 3 elements (median): rung 1 1 s, rung 1 + 4 40 s (with the shape fits), the gstep and tail rungs + 4 1 and 2 s (shapes given).

## What this does not test

- **A wrong model.** The generator and the model share their physics (above). On real spectra the fixed list of other lines in the sizing window, the Si escape and the peak's own rate shift each move the held scatter (`lss_core/fitcore/scatter.py`'s caveats).
- **A real rate law.** SL1d, SL2b and SL2c use an invented law; only the scatter is blurred, not the line.
- **The held scatter's own error.** It is held as a fixed term, so the line's stated error leaves it out. Here, where the model is right, the pull SD with the scatter held is 1.09 (Gaussian) and 1.19 (tail); on real spectra a wrong model's error has no error bar at all.
- **A series at one beam energy.** Every scan here steps the beam across the edge.
- **Other lines in the sizing window.** None are drawn besides the line's own Kbeta; `ElementsOptions.scatter_lines` names them on real data.

## Remake

    python -m fitstudies.scatter_ladder run --out docs/studies/scatter_ladder    # seeds 6, jobs 9, wall 253 s
    python -m fitstudies.scatter_ladder figures --out docs/studies/scatter_ladder
